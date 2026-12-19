import datetime as dt

from pydantic import BaseModel, Field, model_validator

from app.models.attendance import AttendanceStatus


class AttendanceEntry(BaseModel):
    student_id: int
    status: AttendanceStatus


class AttendanceMarkRequest(BaseModel):
    batch_id: int
    date: dt.date
    records: list[AttendanceEntry] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def no_duplicate_students(self) -> "AttendanceMarkRequest":
        ids = [r.student_id for r in self.records]
        if len(ids) != len(set(ids)):
            raise ValueError("Each student may appear only once in records")
        return self


class AttendanceMarkResult(BaseModel):
    batch_id: int
    date: dt.date
    created: int
    updated: int


class AttendanceRead(BaseModel):
    id: int
    student_id: int
    student_name: str
    date: dt.date
    status: AttendanceStatus
