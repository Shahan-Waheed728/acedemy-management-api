import datetime as dt

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.attendance import AttendanceMarkRequest, AttendanceMarkResult, AttendanceRead
from app.services import attendance as attendance_service

router = APIRouter()


@router.post("/mark", response_model=AttendanceMarkResult)
async def mark_attendance(
    data: AttendanceMarkRequest, db: DbSession, _: CurrentUser
) -> AttendanceMarkResult:
    return await attendance_service.mark_attendance(db, data)


@router.get("", response_model=list[AttendanceRead])
async def list_attendance(
    db: DbSession, _: CurrentUser, batch_id: int, date: dt.date
) -> list[AttendanceRead]:
    return await attendance_service.list_attendance(db, batch_id, date)
