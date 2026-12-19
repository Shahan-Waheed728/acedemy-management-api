import datetime as dt
from enum import StrEnum

from sqlalchemy import Date, Enum, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AttendanceStatus(StrEnum):
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    LEAVE = "LEAVE"


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (
        # One record per student per day; also the target of the upsert.
        UniqueConstraint("student_id", "date", name="uq_attendance_student_date"),
        # Serves "who is absent today" and "everything on this date".
        Index("ix_attendance_date_status", "date", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="RESTRICT"))
    date: Mapped[dt.date] = mapped_column(Date)
    status: Mapped[AttendanceStatus] = mapped_column(Enum(AttendanceStatus, name="attendance_status"))
