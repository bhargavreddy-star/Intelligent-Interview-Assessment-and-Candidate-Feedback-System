from fastapi import APIRouter

from schemas.analytics_schema import (
    AnalyticsRequest
)

from services.analytics_service import (
    get_analytics
)

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"]
)

@router.post("/dashboard")
def analytics(
    data: AnalyticsRequest
):
    return get_analytics(data)