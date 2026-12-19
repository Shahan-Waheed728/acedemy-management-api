from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class BatchBase(BaseModel):
    name: str = Field(min_length=1, max_length=100, examples=["Class 9-A"])
    timing: str = Field(min_length=1, max_length=100, examples=["4:00 PM - 6:00 PM"])
    monthly_fee: Decimal = Field(gt=0, max_digits=10, decimal_places=2)


class BatchCreate(BatchBase):
    pass


class BatchUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    timing: str | None = Field(default=None, min_length=1, max_length=100)
    monthly_fee: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)


class BatchRead(BatchBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
