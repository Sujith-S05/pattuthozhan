"""Database-backed subsidy eligibility checks."""
from bson.errors import InvalidId
from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, status

from app.models import Farmer, Scheme
from app.models.auth import AccountRole, AuthSession
from app.schemas.eligibility import SchemeCheckOut, SchemeCheckRequest
from app.security import require_roles
from app.services.scheme_eligibility import evaluate_scheme

router = APIRouter(prefix="/api/schemes", tags=["Subsidy Navigator"])


@router.post("/check-eligibility", response_model=SchemeCheckOut)
async def check_eligibility(
    payload: SchemeCheckRequest,
    session: AuthSession = Depends(require_roles(AccountRole.FARMER, AccountRole.ADMIN)),
) -> SchemeCheckOut:
    try:
        farmer_id = PydanticObjectId(payload.farmer_id)
    except (InvalidId, TypeError) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "farmer_id is not a valid ID.") from exc

    if session.role == AccountRole.FARMER and str(session.profile_id) != str(farmer_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only check schemes for your own passbook.")
    farmer = await Farmer.get(farmer_id)
    if farmer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Farmer passbook not found.")

    acreage = payload.landholding_acreage
    if acreage is None:
        acreage = farmer.total_acreage
    schemes = await Scheme.find({"is_active": True}).sort("scheme_code").to_list()
    return SchemeCheckOut(
        farmer_id=str(farmer.id),
        farmer_name=farmer.name,
        landholding_acreage=acreage,
        schemes=[evaluate_scheme(scheme, farmer, acreage) for scheme in schemes],
        disclaimer_en="Eligibility is indicative, based on the scheme rules currently stored. Confirm current conditions and G.O. details with your Sericulture Officer before applying.",
        disclaimer_ta="சேமிக்கப்பட்டுள்ள திட்ட விதிகளின் அடிப்படையில் இது ஒரு ஆரம்ப மதிப்பீடு. விண்ணப்பிக்கும் முன் தற்போதைய நிபந்தனைகள் மற்றும் அரசாணை விவரங்களை பட்டுவளர்ச்சி அலுவலரிடம் உறுதிப்படுத்தவும்.",
    )
