from decimal import Decimal

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import today
from app.models.attendance import Attendance, AttendanceStatus
from app.models.fee import Fee
from app.models.student import Student
from app.schemas.dashboard import DashboardSummary


def build_summary_query(month: str, day) -> Select:
    # Fee money: one aggregate pass over this month's fees (index: month, status).
    fees = (
        select(
            func.coalesce(func.sum(Fee.paid_amount), 0).label("collected"),
            func.coalesce(func.sum(Fee.total_amount - Fee.paid_amount), 0).label("pending"),
        )
        .where(Fee.month == month)
        .subquery("fees_month")
    )
    students = (
        select(func.count()).select_from(Student).where(Student.is_active.is_(True)).scalar_subquery()
    )
    absent = (
        select(func.count())
        .select_from(Attendance)
        .where(Attendance.date == day, Attendance.status == AttendanceStatus.ABSENT)
        .scalar_subquery()
    )
    # An aggregate without GROUP BY always yields exactly one row, so the whole
    # dashboard is ONE statement / ONE round trip to the database.
    return select(
        students.label("total_students"),
        fees.c.collected,
        fees.c.pending,
        absent.label("total_absent_today"),
    ).select_from(fees)


async def get_summary(db: AsyncSession) -> DashboardSummary:
    now = today()
    row = (await db.execute(build_summary_query(now.strftime("%Y-%m"), now))).one()
    return DashboardSummary(
        total_students=row.total_students,
        total_collected_this_month=Decimal(row.collected),
        total_pending_this_month=Decimal(row.pending),
        total_absent_today=row.total_absent_today,
    )
