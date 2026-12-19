from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import DbSession, Limit, Skip, require_owner
from app.models.batch import Batch
from app.schemas.batch import BatchCreate, BatchRead, BatchUpdate
from app.schemas.common import Page
from app.services import batch as batch_service

# Every batch endpoint is OWNER-only.
router = APIRouter(dependencies=[Depends(require_owner)])


@router.post("", response_model=BatchRead, status_code=status.HTTP_201_CREATED)
async def create_batch(data: BatchCreate, db: DbSession) -> Batch:
    return await batch_service.create_batch(db, data)


@router.get("", response_model=Page[BatchRead])
async def list_batches(
    db: DbSession,
    skip: Skip = 0,
    limit: Limit = 20,
    search: str | None = Query(default=None, max_length=100),
) -> Page[BatchRead]:
    items, total = await batch_service.list_batches(db, skip=skip, limit=limit, search=search)
    return Page[BatchRead](items=items, total=total, skip=skip, limit=limit)


@router.get("/{batch_id}", response_model=BatchRead)
async def get_batch(batch_id: int, db: DbSession) -> Batch:
    return await batch_service.get_batch(db, batch_id)


@router.patch("/{batch_id}", response_model=BatchRead)
async def update_batch(batch_id: int, data: BatchUpdate, db: DbSession) -> Batch:
    return await batch_service.update_batch(db, batch_id, data)


@router.delete("/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_batch(batch_id: int, db: DbSession) -> Response:
    await batch_service.delete_batch(db, batch_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
