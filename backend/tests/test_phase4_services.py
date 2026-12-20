import unittest
from io import BytesIO
from types import SimpleNamespace

from fastapi import HTTPException
from PIL import Image

from app.services.cocoon_grading import demo_grade, parse_roboflow_predictions, validate_image
from app.services.scheme_eligibility import evaluate_scheme


def image_bytes(color: tuple[int, int, int]) -> bytes:
    image = Image.new("RGB", (32, 32), color)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def sample_farmer() -> SimpleNamespace:
    return SimpleNamespace(
        sericulture_category="MULBERRY",
        social_category="GENERAL",
        purpose="REELING_COCOON",
        shed_status="NONE",
        mulberry_plots=[],
        seed_act_reg_no=None,
        soil_health_card=False,
    )


def sample_scheme() -> SimpleNamespace:
    return SimpleNamespace(
        scheme_code="TEST_SUPPORT",
        scheme_family="TEST",
        name_en="Test support",
        name_ta="சோதனை உதவி",
        description_en="Test scheme",
        description_ta="சோதனை திட்டம்",
        sericulture_categories=["MULBERRY"],
        eligibility=SimpleNamespace(
            social_categories=[],
            purposes=[],
            min_acreage=0.5,
            max_acreage=None,
            shed_statuses=["NONE"],
            requires_irrigated_plot=False,
            requires_seed_act_reg=False,
            requires_soil_health_card=False,
        ),
        funding_patterns=[],
        components_en=[],
        components_ta=[],
        verified=False,
        go_reference=SimpleNamespace(go_number=None),
        source_url=None,
    )


class SchemeEligibilityTests(unittest.TestCase):
    def test_minimum_acreage_is_reported_as_ineligible_reason(self) -> None:
        result = evaluate_scheme(sample_scheme(), sample_farmer(), 0.25)
        self.assertFalse(result.eligible)
        self.assertIn("Landholding must be at least 0.5 acres.", result.reasons_en)

    def test_matching_category_acreage_and_shed_pass(self) -> None:
        result = evaluate_scheme(sample_scheme(), sample_farmer(), 1.0)
        self.assertTrue(result.eligible)
        self.assertEqual(result.reasons_en, [])


class CocoonGradingTests(unittest.TestCase):
    def test_demo_analysis_is_deterministic_and_sums_to_100(self) -> None:
        content = image_bytes((245, 235, 210))
        validate_image(content)
        first = demo_grade(content)
        second = demo_grade(content)
        self.assertEqual(first, second)
        self.assertAlmostEqual(sum(first), 100.0)

    def test_invalid_image_is_rejected(self) -> None:
        with self.assertRaises(HTTPException) as raised:
            validate_image(b"not an image")
        self.assertEqual(raised.exception.status_code, 415)

    def test_roboflow_prediction_labels_are_counted(self) -> None:
        good, defective, count = parse_roboflow_predictions({
            "predictions": [
                {"class": "good_cocoon"},
                {"class": "defective_cocoon"},
                {"class": "good_cocoon"},
            ]
        })
        self.assertEqual((good, defective, count), (66.7, 33.3, 3))

    def test_unsupported_roboflow_label_is_not_assumed_good(self) -> None:
        with self.assertRaises(HTTPException) as raised:
            parse_roboflow_predictions({"predictions": [{"class": "grade_b"}]})
        self.assertEqual(raised.exception.status_code, 502)
