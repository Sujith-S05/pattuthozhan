"""Farmer-recorded cocoon sales and account-scoped purchase history."""
from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.models import AccountRole, AuthSession, CocoonBuyer, CocoonMarket, CocoonSale, Farmer
from app.models.common import normalise_phone
from app.schemas.sales import SaleCreate, SaleHistoryOut, SaleOut
from app.security import require_roles

router = APIRouter(prefix="/api/sales", tags=["Sales history"])


def _sale_out(sale: CocoonSale) -> SaleOut:
    return SaleOut(
        id=str(sale.id),
        farmer_id=sale.farmer_id,
        farmer_name=sale.farmer_name,
        buyer_id=sale.buyer_id,
        buyer_phone=sale.buyer_phone,
        market_code=sale.market_code,
        auction_date=sale.auction_date,
        variety=sale.variety,
        weight_kg=sale.weight_kg,
        rate_per_kg=sale.rate_per_kg,
        total_amount_inr=sale.total_amount_inr,
        created_at=sale.created_at,
    )


async def _sales(query: dict, limit: int, skip: int) -> SaleHistoryOut:
    total = await CocoonSale.find(query).count()
    rows = await CocoonSale.find(query).sort("-auction_date", "-created_at").skip(skip).limit(limit).to_list()
    return SaleHistoryOut(items=[_sale_out(row) for row in rows], total=total)


@router.post("", response_model=SaleOut, status_code=status.HTTP_201_CREATED)
async def record_sale(
    payload: SaleCreate,
    session: AuthSession = Depends(require_roles(AccountRole.FARMER)),
) -> SaleOut:
    if session.profile_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Farmer session has no passbook.")
    farmer = await Farmer.get(PydanticObjectId(session.profile_id))
    if farmer is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Farmer passbook no longer exists.")
    market = await CocoonMarket.find_one({"market_code": payload.market_code, "is_active": True})
    if market is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Select an active cocoon market.")

    buyer_phone = None
    buyer_id = None
    if payload.buyer_phone:
        try:
            buyer_phone = normalise_phone(payload.buyer_phone)
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Invalid buyer phone: {exc}") from exc
        buyer = await CocoonBuyer.find_one({"phone": buyer_phone})
        if buyer:
            buyer_id = str(buyer.id)

    sale = CocoonSale(
        farmer_id=str(farmer.id),
        farmer_name=farmer.name,
        buyer_id=buyer_id,
        buyer_phone=buyer_phone,
        market_code=payload.market_code,
        auction_date=payload.auction_date,
        variety=payload.variety,
        weight_kg=payload.weight_kg,
        rate_per_kg=payload.rate_per_kg,
        total_amount_inr=round(payload.weight_kg * payload.rate_per_kg, 2),
    )
    await sale.insert()
    return _sale_out(sale)


@router.get("/mine", response_model=SaleHistoryOut)
async def farmer_sales(
    limit: int = Query(default=50, ge=1, le=100),
    skip: int = Query(default=0, ge=0),
    session: AuthSession = Depends(require_roles(AccountRole.FARMER)),
) -> SaleHistoryOut:
    if session.profile_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Farmer session has no passbook.")
    return await _sales({"farmer_id": session.profile_id}, limit, skip)


@router.get("/purchases", response_model=SaleHistoryOut)
async def buyer_purchases(
    limit: int = Query(default=50, ge=1, le=100),
    skip: int = Query(default=0, ge=0),
    session: AuthSession = Depends(require_roles(AccountRole.BUYER)),
) -> SaleHistoryOut:
    if session.profile_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Buyer session has no account profile.")
    return await _sales({"buyer_id": session.profile_id}, limit, skip)


@router.get("/admin/all", response_model=SaleHistoryOut)
async def admin_sales(
    limit: int = Query(default=100, ge=1, le=200),
    skip: int = Query(default=0, ge=0),
    session: AuthSession = Depends(require_roles(AccountRole.ADMIN)),
) -> SaleHistoryOut:
    _ = session
    return await _sales({}, limit, skip)
