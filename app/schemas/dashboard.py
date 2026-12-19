from decimal import Decimal

from pydantic import BaseModel


class DashboardSummary(BaseModel):
    total_students: int  # active students
    total_collected_this_month: Decimal
    total_pending_this_month: Decimal
    total_absent_today: int
