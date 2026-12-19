import datetime as dt

from sqlalchemy import literal_column, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, NotFoundError
from app.core.time import today
from app.models.attendance import Attendance
from app.models.batch import Batch
from app.models.student import Student
from app.schemas.attendance import AttendanceMarkRequest, AttendanceMarkResult, AttendanceRead


async def mark_attendance(db: AsyncSession, data: AttendanceMarkRequest) -> AttendanceMarkResult:
    if data.date > today():
        raise BadRequestError("Cannot mark attendance for a future date")
    if await db.get(Batch, data.batch_id) is None:
        raise NotFoundError("Batch not found")

    # Every student in the request must belong to this batch (one query, not one per student).
    requested = {r.student_id for r in data.records}
    members = set(
        (
            await db.scalars(
                select(Student.id).where(Student.batch_id == data.batch_id, Student.id.in_(requested))
            )
        ).all()
    )
    if requested - members:
        raise BadRequestError(f"Students not in this batch: {sorted(requested - members)}")

    # Sorted so concurrent requests lock rows in the same order (no deadlocks).
    rows = [
        {"student_id": r.student_id, "date": data.date, "status": r.status}
        for r in sorted(data.records, key=lambda r: r.student_id)
    ]
    stmt = pg_insert(Attendance).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=["student_id", "date"], set_={"status": stmt.excluded.status}
    ).returning(literal_column("(xmax = 0)").label("inserted"))  # true = new row, false = updated

    inserted_flags = (await db.execute(stmt)).scalars().all()
    await db.commit()

    created = sum(inserted_flags)
    return AttendanceMarkResult(
        batch_id=data.batch_id, date=data.date, created=created, updated=len(rows) - created
    )


async def list_attendance(db: AsyncSession, batch_id: int, date: dt.date) -> list[AttendanceRead]:
    if await db.get(Batch, batch_id) is None:
        raise NotFoundError("Batch not found")
    result = await db.execute(
        select(Attendance, Student.full_name)
        .join(Student, Student.id == Attendance.student_id)
        .where(Student.batch_id == batch_id, Attendance.date == date)
        .order_by(Student.full_name, Attendance.id)
    )
    return [
        AttendanceRead(
            id=a.id, student_id=a.student_id, student_name=name, date=a.date, status=a.status
        )
        for a, name in result.all()
    ]
