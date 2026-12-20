"""Rule evaluation for database-backed subsidy schemes."""
from app.models.farmer import Farmer
from app.models.scheme import Scheme
from app.schemas.eligibility import FundingPatternOut, SchemeMatchOut


def _value(value: object) -> str:
    return str(getattr(value, "value", value))


def evaluate_scheme(scheme: Scheme, farmer: Farmer, acreage: float) -> SchemeMatchOut:
    reasons: list[tuple[str, str]] = []
    category = _value(farmer.sericulture_category)
    social_category = _value(farmer.social_category)
    purpose = _value(farmer.purpose)
    shed_status = _value(farmer.shed_status)
    rules = scheme.eligibility

    if category not in {_value(item) for item in scheme.sericulture_categories}:
        reasons.append(("Scheme does not cover your sericulture category.", "இந்தத் திட்டம் உங்கள் பட்டுவளர்ப்பு வகைக்குப் பொருந்தாது."))
    if rules.social_categories and social_category not in {_value(item) for item in rules.social_categories}:
        reasons.append(("Your social category does not meet this scheme rule.", "உங்கள் சமூகப் பிரிவு இந்தத் திட்ட விதிக்குப் பொருந்தவில்லை."))
    if rules.purposes and purpose not in {_value(item) for item in rules.purposes}:
        reasons.append(("Your sericulture purpose does not meet this scheme rule.", "உங்கள் பட்டுவளர்ப்பு நோக்கம் இந்தத் திட்ட விதிக்குப் பொருந்தவில்லை."))
    if rules.min_acreage is not None and acreage < rules.min_acreage:
        reasons.append((f"Landholding must be at least {rules.min_acreage:g} acres.", f"நிலம் குறைந்தது {rules.min_acreage:g} ஏக்கர் இருக்க வேண்டும்."))
    if rules.max_acreage is not None and acreage > rules.max_acreage:
        reasons.append((f"Landholding must not exceed {rules.max_acreage:g} acres.", f"நிலம் {rules.max_acreage:g} ஏக்கருக்கு மிகாமல் இருக்க வேண்டும்."))
    if rules.shed_statuses and shed_status not in {_value(item) for item in rules.shed_statuses}:
        reasons.append(("Your rearing-shed status does not meet this scheme rule.", "உங்கள் புழு வளர்ப்பு மனை நிலை இந்தத் திட்ட விதிக்குப் பொருந்தவில்லை."))
    if rules.requires_irrigated_plot and not any(
        _value(plot.irrigation) == "IRRIGATED" for plot in farmer.mulberry_plots
    ):
        reasons.append(("At least one irrigated plot is required.", "குறைந்தது ஒரு நீர்ப்பாசன நிலம் தேவை."))
    if rules.requires_seed_act_reg and not farmer.seed_act_reg_no:
        reasons.append(("A Seed Act registration number is required.", "விதைச் சட்டப் பதிவு எண் தேவை."))
    if rules.requires_soil_health_card and not farmer.soil_health_card:
        reasons.append(("A Soil Health Card is required.", "மண் வள அட்டை தேவை."))

    matching_pattern = next(
        (
            pattern for pattern in scheme.funding_patterns
            if social_category in {_value(item) for item in pattern.social_categories}
        ),
        None,
    )
    if scheme.funding_patterns and matching_pattern is None:
        reasons.append(("A funding pattern is not defined for your social category.", "உங்கள் சமூகப் பிரிவுக்கான நிதிப் பங்கு குறிப்பிடப்படவில்லை."))

    funding_pattern = (
        FundingPatternOut(
            label=matching_pattern.label,
            central_pct=matching_pattern.central_pct,
            state_pct=matching_pattern.state_pct,
            beneficiary_pct=matching_pattern.beneficiary_pct,
        )
        if matching_pattern
        else None
    )
    return SchemeMatchOut(
        scheme_code=scheme.scheme_code,
        scheme_family=scheme.scheme_family,
        name_en=scheme.name_en,
        name_ta=scheme.name_ta,
        description_en=scheme.description_en,
        description_ta=scheme.description_ta,
        components_en=scheme.components_en,
        components_ta=scheme.components_ta,
        eligible=not reasons,
        reasons_en=[reason[0] for reason in reasons],
        reasons_ta=[reason[1] for reason in reasons],
        funding_pattern=funding_pattern,
        verified=scheme.verified,
        go_number=scheme.go_reference.go_number,
        source_url=scheme.source_url,
    )
