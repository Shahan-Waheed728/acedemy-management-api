from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_owner
from app.schemas.dashboard import DashboardSummary
from app.services import dashboard as dashboard_service

router = APIRouter(dependencies=[Depends(require_owner)])


@router.get("/summary", response_model=DashboardSummary)
async def summary(db: DbSession) -> DashboardSummary:
    return await dashboard_service.get_summary(db)
