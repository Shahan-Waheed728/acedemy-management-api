from datetime import date
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, Date, Enum, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FeeStatus(StrEnum):
    PAID = "PAID"
    UNPAID = "UNPAID"
    PARTIAL = "PARTIAL"


class Fee(Base):
    __tablename__ = "fees"
    __table_args__ = (
        # One fee per student per month, enforced by the database itself.
        UniqueConstraint("student_id", "month", name="uq_fees_student_month"),
        CheckConstraint("total_amount > 0", name="ck_fees_total_positive"),
        CheckConstraint("paid_amount >= 0 AND paid_amount <= total_amount", name="ck_fees_paid_range"),
        CheckConstraint("month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'", name="ck_fees_month_format"),
        Index("ix_fees_month_status", "month", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="RESTRICT"))
    month: Mapped[str] = mapped_column(String(7))  # "2026-03"
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    status: Mapped[FeeStatus] = mapped_column(Enum(FeeStatus, name="fee_status"), default=FeeStatus.UNPAID)
    due_date: Mapped[date] = mapped_column(Date)
