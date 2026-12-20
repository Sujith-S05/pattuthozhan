"""Farmer DFL requests and supplier order inbox."""
from datetime import date, timedelta

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, status

from app.models import (
    AccountRole,
    AuthSession,
    Farmer,
    UsernameCredential,
    WormOrder,
    WormOrderStatus,
    WormSupplier,
)
from app.schemas.worms import (
    WormOrderCreate,
    WormOrderOut,
    WormOrderStatusUpdate,
    WormSupplierOut,
)
from app.security import require_roles
from app.utils.time import today_ist, utcnow

router = APIRouter(prefix="/api/worms", tags=["Silkworm DFL orders"])
MAX_ORDER_DAYS_AHEAD = 14


def _order_out(order: WormOrder) -> WormOrderOut:
    return WormOrderOut(
        id=str(order.id),
        farmer_username=order.farmer_username,
        farmer_name=order.farmer_name,
        farmer_village=order.farmer_village,
        farmer_taluk_cluster=order.farmer_taluk_cluster,
        supplier_username=order.supplier_username,
        supplier_name=order.supplier_name,
        quantity_dfls=order.quantity_dfls,
        requested_date=order.requested_date,
        status=order.status,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


def _validate_requested_date(value: str) -> None:
    selected = date.fromisoformat(value)
    today = today_ist()
    if selected < today or selected > today + timedelta(days=MAX_ORDER_DAYS_AHEAD):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"Choose a delivery date from today through the next {MAX_ORDER_DAYS_AHEAD} days.",
        )


async def _farmer_for_session(session: AuthSession) -> Farmer:
    if session.profile_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Farmer session has no profile.")
    try:
        farmer = await Farmer.get(PydanticObjectId(session.profile_id))
    except (TypeError, ValueError):
        farmer = None
    if farmer is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Farmer profile no longer exists.")
    return farmer


async def _supplier_username(supplier: WormSupplier) -> str:
    credential = await UsernameCredential.find_one(
        {"role": AccountRole.WORM_SUPPLIER.value, "profile_id": str(supplier.id)}
    )
    if credential is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Supplier account is missing its username.")
    return credential.username


@router.get("/suppliers", response_model=list[WormSupplierOut])
async def suggested_suppliers(
    session: AuthSession = Depends(require_roles(AccountRole.FARMER)),
) -> list[WormSupplierOut]:
    farmer = await _farmer_for_session(session)
    suppliers = await WormSupplier.find(
        {"taluk_cluster": farmer.taluk_cluster}
    ).sort("village", "name").limit(100).to_list()
    result = []
    for supplier in suppliers:
        result.append(
            WormSupplierOut(
                id=str(supplier.id),
                username=await _supplier_username(supplier),
                name=supplier.name,
                village=supplier.village,
                taluk_cluster=supplier.taluk_cluster,
            )
        )
    return result


@router.post("/orders", response_model=WormOrderOut, status_code=status.HTTP_201_CREATED)
async def place_order(
    payload: WormOrderCreate,
    session: AuthSession = Depends(require_roles(AccountRole.FARMER)),
) -> WormOrderOut:
    farmer = await _farmer_for_session(session)
    _validate_requested_date(payload.requested_date)
    credential = await UsernameCredential.find_one(
        {"role": AccountRole.FARMER.value, "profile_id": str(farmer.id)}
    )
    if credential is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Set up a username and password before ordering DFLs.")
    try:
        supplier_id = PydanticObjectId(payload.supplier_id)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Choose a valid supplier.") from exc
    supplier = await WormSupplier.get(supplier_id)
    if supplier is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Supplier not found.")
    if supplier.taluk_cluster != farmer.taluk_cluster:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Choose a supplier serving your taluk cluster.")
    supplier_username = await _supplier_username(supplier)

    order = WormOrder(
        farmer_id=str(farmer.id),
        farmer_username=credential.username,
        farmer_name=farmer.name,
        farmer_village=farmer.village,
        farmer_taluk_cluster=farmer.taluk_cluster,
        supplier_id=str(supplier.id),
        supplier_username=supplier_username,
        supplier_name=supplier.name,
        quantity_dfls=payload.quantity_dfls,
        requested_date=payload.requested_date,
    )
    await order.insert()
    return _order_out(order)


@router.get("/orders/mine", response_model=list[WormOrderOut])
async def farmer_orders(
    session: AuthSession = Depends(require_roles(AccountRole.FARMER)),
) -> list[WormOrderOut]:
    farmer = await _farmer_for_session(session)
    rows = await WormOrder.find({"farmer_id": str(farmer.id)}).sort("-created_at").limit(100).to_list()
    return [_order_out(order) for order in rows]


@router.get("/orders/inbox", response_model=list[WormOrderOut])
async def supplier_orders(
    session: AuthSession = Depends(require_roles(AccountRole.WORM_SUPPLIER)),
) -> list[WormOrderOut]:
    if session.profile_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Supplier session has no profile.")
    rows = await WormOrder.find({"supplier_id": session.profile_id}).sort("-created_at").limit(100).to_list()
    return [_order_out(order) for order in rows]


@router.patch("/orders/{order_id}/status", response_model=WormOrderOut)
async def update_order_status(
    order_id: str,
    payload: WormOrderStatusUpdate,
    session: AuthSession = Depends(require_roles(AccountRole.WORM_SUPPLIER)),
) -> WormOrderOut:
    if session.profile_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Supplier session has no profile.")
    try:
        order = await WormOrder.get(PydanticObjectId(order_id))
    except (TypeError, ValueError):
        order = None
    if order is None or order.supplier_id != session.profile_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found.")
    allowed = {
        WormOrderStatus.PENDING: {WormOrderStatus.ACCEPTED, WormOrderStatus.REJECTED},
        WormOrderStatus.ACCEPTED: {WormOrderStatus.COMPLETED},
        WormOrderStatus.REJECTED: set(),
        WormOrderStatus.COMPLETED: set(),
    }
    if payload.status not in allowed[order.status]:
        raise HTTPException(status.HTTP_409_CONFLICT, "This order status cannot be changed that way.")
    order.status = payload.status
    order.updated_at = utcnow()
    await order.save()
    return _order_out(order)
