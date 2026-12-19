from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.batch import Batch
from app.models.student import Student
from app.schemas.student import StudentCreate, StudentUpdate
from app.services.common import like_pattern


async def _ensure_batch_exists(db: AsyncSession, batch_id: int) -> None:
    if await db.get(Batch, batch_id) is None:
        raise NotFoundError("Batch not found")


async def get_student(db: AsyncSession, student_id: int) -> Student:
    student = await db.get(Student, student_id)
    if student is None:
        raise NotFoundError("Student not found")
    return student


async def list_students(
    db: AsyncSession,
    *,
    skip: int,
    limit: int,
    search: str | None,
    batch_id: int | None,
    is_active: bool | None,
) -> tuple[Sequence[Student], int]:
    stmt = select(Student)
    if search:
        pattern = like_pattern(search)
        stmt = stmt.where(
            or_(
                Student.full_name.ilike(pattern, escape="\\"),
                Student.phone.ilike(pattern, escape="\\"),
            )
        )
    if batch_id is not None:
        stmt = stmt.where(Student.batch_id == batch_id)
    if is_active is not None:
        stmt = stmt.where(Student.is_active == is_active)

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = await db.scalars(stmt.order_by(Student.id).offset(skip).limit(limit))
    return rows.all(), total


async def create_student(db: AsyncSession, data: StudentCreate) -> Student:
    await _ensure_batch_exists(db, data.batch_id)
    student = Student(**data.model_dump())
    db.add(student)
    await db.commit()
    return student


async def update_student(db: AsyncSession, student_id: int, data: StudentUpdate) -> Student:
    student = await get_student(db, student_id)
    changes = data.model_dump(exclude_none=True)
    if "batch_id" in changes:
        await _ensure_batch_exists(db, changes["batch_id"])
    for field, value in changes.items():
        setattr(student, field, value)
    await db.commit()
    return student


async def delete_student(db: AsyncSession, student_id: int) -> None:
    student = await get_student(db, student_id)
    await db.delete(student)
    try:
        await db.commit()
    except IntegrityError:  # fees (and later attendance) still reference this student
        await db.rollback()
        raise ConflictError("Student has fee or attendance records and cannot be deleted; set is_active to false instead")
