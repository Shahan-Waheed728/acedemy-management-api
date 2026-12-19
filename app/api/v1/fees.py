from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, Limit, Skip, require_owner
from app.models.fee import Fee, FeeStatus
from app.schemas.common import Page
from app.schemas.fee import (
    DefaulterRead,
    FeeGenerateRequest,
    FeeGenerateResult,
    FeeRead,
    Month,
    PaymentCreate,
)
from app.services import fee as fee_service

# Money endpoints are OWNER-only.
router = APIRouter(dependencies=[Depends(require_owner)])


@router.post("/generate", response_model=FeeGenerateResult)
async def generate_fees(data: FeeGenerateRequest, db: DbSession) -> FeeGenerateResult:
    return await fee_service.generate_fees(db, data)


@router.get("/defaulters", response_model=Page[DefaulterRead])
async def list_defaulters(
    db: DbSession,
    skip: Skip = 0,
    limit: Limit = 20,
    month: Month | None = Query(default=None, description="Defaults to the current month"),
    include_partial: bool = Query(default=False, description="Also include PARTIAL fees"),
) -> Page[DefaulterRead]:
    items, total = await fee_service.list_defaulters(
        db, skip=skip, limit=limit, month=month, include_partial=include_partial
    )
    return Page[DefaulterRead](items=items, total=total, skip=skip, limit=limit)


@router.get("", response_model=Page[FeeRead])
async def list_fees(
    db: DbSession,
    skip: Skip = 0,
    limit: Limit = 20,
    status_filter: FeeStatus | None = Query(default=None, alias="status"),
    batch_id: int | None = None,
    month: Month | None = None,
    student_id: int | None = None,
) -> Page[FeeRead]:
    items, total = await fee_service.list_fees(
        db,
        skip=skip,
        limit=limit,
        status=status_filter,
        batch_id=batch_id,
        month=month,
        student_id=student_id,
    )
    return Page[FeeRead](items=items, total=total, skip=skip, limit=limit)


@router.post("/{fee_id}/pay", response_model=FeeRead)
async def pay_fee(fee_id: int, data: PaymentCreate, db: DbSession) -> Fee:
    return await fee_service.pay_fee(db, fee_id, data.amount_paid)
