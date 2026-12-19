from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, computed_field

from app.models.fee import FeeStatus

Month = Annotated[str, StringConstraints(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")]


class FeeGenerateRequest(BaseModel):
    batch_id: int
    month: Month = Field(examples=["2026-03"])
    due_date: date | None = Field(default=None, description="Defaults to the 10th of the month")


class FeeGenerateResult(BaseModel):
    batch_id: int
    month: str
    created: int
    skipped: int


class PaymentCreate(BaseModel):
    amount_paid: Decimal = Field(gt=0, max_digits=10, decimal_places=2)


class FeeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    month: str
    total_amount: Decimal
    paid_amount: Decimal
    status: FeeStatus
    due_date: date

    @computed_field  # type: ignore[prop-decorator]
    @property
    def balance(self) -> Decimal:
        return self.total_amount - self.paid_amount


class DefaulterRead(BaseModel):
    student_id: int
    full_name: str
    phone: str
    guardian_phone: str
    batch_id: int
    fee_id: int
    month: str
    total_amount: Decimal
    paid_amount: Decimal
    status: FeeStatus
    due_date: date

    @computed_field  # type: ignore[prop-decorator]
    @property
    def balance(self) -> Decimal:
        return self.total_amount - self.paid_amount
