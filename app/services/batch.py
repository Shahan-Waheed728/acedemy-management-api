from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.batch import Batch
from app.models.student import Student
from app.schemas.batch import BatchCreate, BatchUpdate
from app.services.common import like_pattern


async def get_batch(db: AsyncSession, batch_id: int) -> Batch:
    batch = await db.get(Batch, batch_id)
    if batch is None:
        raise NotFoundError("Batch not found")
    return batch


async def list_batches(
    db: AsyncSession, *, skip: int, limit: int, search: str | None
) -> tuple[Sequence[Batch], int]:
    stmt = select(Batch)
    if search:
        stmt = stmt.where(Batch.name.ilike(like_pattern(search), escape="\\"))
    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await db.scalars(stmt.order_by(Batch.id).offset(skip).limit(limit))
    return rows.all(), total


async def _commit(db: AsyncSession) -> None:
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ConflictError("A batch with this name already exists")


async def create_batch(db: AsyncSession, data: BatchCreate) -> Batch:
    batch = Batch(**data.model_dump())
    db.add(batch)
    await _commit(db)
    return batch


async def update_batch(db: AsyncSession, batch_id: int, data: BatchUpdate) -> Batch:
    batch = await get_batch(db, batch_id)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(batch, field, value)
    await _commit(db)
    return batch


async def delete_batch(db: AsyncSession, batch_id: int) -> None:
    batch = await get_batch(db, batch_id)
    student_count = await db.scalar(
        select(func.count()).select_from(Student).where(Student.batch_id == batch_id)
    )
    if student_count:
        raise ConflictError("Cannot delete a batch that still has students")
    await db.delete(batch)
    await db.commit()
