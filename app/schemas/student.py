from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?\d{7,15}$")]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]


class StudentBase(BaseModel):
    full_name: FullName
    phone: Phone
    guardian_phone: Phone
    batch_id: int
    admission_date: date = Field(default_factory=date.today)
    is_active: bool = True


class StudentCreate(StudentBase):
    pass


class StudentUpdate(BaseModel):
    full_name: FullName | None = None
    phone: Phone | None = None
    guardian_phone: Phone | None = None
    batch_id: int | None = None
    admission_date: date | None = None
    is_active: bool | None = None


class StudentRead(StudentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
