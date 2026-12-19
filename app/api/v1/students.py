from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import CurrentUser, DbSession, Limit, Skip, require_owner
from app.models.student import Student
from app.schemas.common import Page
from app.schemas.student import StudentCreate, StudentRead, StudentUpdate
from app.services import student as student_service

router = APIRouter()


@router.get("", response_model=Page[StudentRead])
async def list_students(
    db: DbSession,
    _: CurrentUser,
    skip: Skip = 0,
    limit: Limit = 20,
    search: str | None = Query(default=None, max_length=100, description="Name or phone"),
    batch_id: int | None = None,
    is_active: bool | None = None,
) -> Page[StudentRead]:
    items, total = await student_service.list_students(
        db, skip=skip, limit=limit, search=search, batch_id=batch_id, is_active=is_active
    )
    return Page[StudentRead](items=items, total=total, skip=skip, limit=limit)


@router.get("/{student_id}", response_model=StudentRead)
async def get_student(student_id: int, db: DbSession, _: CurrentUser) -> Student:
    return await student_service.get_student(db, student_id)


@router.post(
    "",
    response_model=StudentRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_owner)],
)
async def create_student(data: StudentCreate, db: DbSession) -> Student:
    return await student_service.create_student(db, data)


@router.patch(
    "/{student_id}", response_model=StudentRead, dependencies=[Depends(require_owner)]
)
async def update_student(student_id: int, data: StudentUpdate, db: DbSession) -> Student:
    return await student_service.update_student(db, student_id, data)


@router.delete(
    "/{student_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_owner)],
)
async def delete_student(student_id: int, db: DbSession) -> Response:
    await student_service.delete_student(db, student_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
