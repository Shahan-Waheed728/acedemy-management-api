from collections.abc import Sequence
from datetime import date
from app.core.time import today
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.batch import Batch
from app.models.fee import Fee, FeeStatus
from app.models.student import Student
from app.schemas.fee import DefaulterRead, FeeGenerateRequest, FeeGenerateResult

DEFAULT_DUE_DAY = 10


def current_month() -> str:
    return today().strftime("%Y-%m")


def default_due_date(month: str) -> date:
    year, mon = (int(part) for part in month.split("-"))
    return date(year, mon, DEFAULT_DUE_DAY)


def compute_status(paid: Decimal, total: Decimal) -> FeeStatus:
    if paid >= total:
        return FeeStatus.PAID
    if paid > 0:
        return FeeStatus.PARTIAL
    return FeeStatus.UNPAID


async def generate_fees(db: AsyncSession, data: FeeGenerateRequest) -> FeeGenerateResult:
    # 1. The batch must exist; its monthly_fee is the price for every student.
    batch = await db.get(Batch, data.batch_id)
    if batch is None:
        raise NotFoundError("Batch not found")

    # 2. Only ACTIVE students of this batch are billable.
    student_ids = (
        await db.scalars(
            select(Student.id).where(Student.batch_id == batch.id, Student.is_active.is_(True))
        )
    ).all()
    if not student_ids:
        return FeeGenerateResult(batch_id=batch.id, month=data.month, created=0, skipped=0)

    # 3. One INSERT ... ON CONFLICT DO NOTHING for the whole batch. The unique
    #    (student_id, month) constraint decides what is "already there", inside the
    #    database, so two simultaneous requests can never create duplicates.
    due_date = data.due_date or default_due_date(data.month)
    rows = [
        {
            "student_id": student_id,
            "month": data.month,
            "total_amount": batch.monthly_fee,  # price is copied (snapshot) at generation time
            "paid_amount": Decimal("0"),
            "status": FeeStatus.UNPAID,
            "due_date": due_date,
        }
        for student_id in student_ids
    ]
    stmt = (
        pg_insert(Fee)
        .values(rows)
        .on_conflict_do_nothing(index_elements=["student_id", "month"])
        .returning(Fee.id)
    )

    # 4. RETURNING only yields rows that were really inserted, so created is exact.
    created = len((await db.execute(stmt)).all())
    await db.commit()

    # 5. Everything eligible that was not inserted already had a fee -> skipped.
    return FeeGenerateResult(
        batch_id=batch.id, month=data.month, created=created, skipped=len(student_ids) - created
    )


async def pay_fee(db: AsyncSession, fee_id: int, amount: Decimal) -> Fee:
    # FOR UPDATE locks the row until commit, so concurrent payments queue up
    # instead of both reading the same old paid_amount (lost update).
    fee = await db.scalar(select(Fee).where(Fee.id == fee_id).with_for_update())
    if fee is None:
        raise NotFoundError("Fee not found")

    remaining = fee.total_amount - fee.paid_amount
    if amount > remaining:
        if remaining == 0:
            raise BadRequestError("This fee is already fully paid")
        raise BadRequestError(f"Payment exceeds the remaining balance of {remaining}")

    fee.paid_amount += amount
    fee.status = compute_status(fee.paid_amount, fee.total_amount)
    await db.commit()
    return fee


async def list_fees(
    db: AsyncSession,
    *,
    skip: int,
    limit: int,
    status: FeeStatus | None,
    batch_id: int | None,
    month: str | None,
    student_id: int | None,
) -> tuple[Sequence[Fee], int]:
    stmt = select(Fee)
    if batch_id is not None:
        stmt = stmt.join(Student, Student.id == Fee.student_id).where(Student.batch_id == batch_id)
    if status is not None:
        stmt = stmt.where(Fee.status == status)
    if month is not None:
        stmt = stmt.where(Fee.month == month)
    if student_id is not None:
        stmt = stmt.where(Fee.student_id == student_id)

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await db.scalars(stmt.order_by(Fee.id).offset(skip).limit(limit))
    return rows.all(), total


async def list_defaulters(
    db: AsyncSession,
    *,
    skip: int,
    limit: int,
    month: str | None,
    include_partial: bool,
) -> tuple[list[DefaulterRead], int]:
    statuses = [FeeStatus.UNPAID, FeeStatus.PARTIAL] if include_partial else [FeeStatus.UNPAID]
    stmt = (
        select(Fee, Student)
        .join(Student, Student.id == Fee.student_id)
        .where(Fee.month == (month or current_month()), Fee.status.in_(statuses))
    )
    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    result = await db.execute(
        stmt.order_by(Student.full_name, Fee.id).offset(skip).limit(limit)
    )
    items = [
        DefaulterRead(
            student_id=student.id,
            full_name=student.full_name,
            phone=student.phone,
            guardian_phone=student.guardian_phone,
            batch_id=student.batch_id,
            fee_id=fee.id,
            month=fee.month,
            total_amount=fee.total_amount,
            paid_amount=fee.paid_amount,
            status=fee.status,
            due_date=fee.due_date,
        )
        for fee, student in result.all()
    ]
    return items, total
