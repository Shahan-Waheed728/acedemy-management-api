from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, String, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.batch import Batch


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(150), index=True)
    phone: Mapped[str] = mapped_column(String(20))
    guardian_phone: Mapped[str] = mapped_column(String(20))
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("batches.id", ondelete="RESTRICT"), index=True
    )
    admission_date: Mapped[date] = mapped_column(Date, default=date.today)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())

    batch: Mapped["Batch"] = relationship(back_populates="students", lazy="raise")
