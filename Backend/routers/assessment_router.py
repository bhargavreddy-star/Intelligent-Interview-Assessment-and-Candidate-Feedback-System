from fastapi import (
    APIRouter,
    Depends
)

from schemas.assessment_schema import (
    AssessmentRequest
)

from services.assessment_service import (
    submit_assessment
)

from dependencies.auth_dependency import (
    get_current_user
)

router = APIRouter(
    prefix="/assessment",
    tags=["Assessment"]
)


@router.post("/submit")
def assessment(
    data: AssessmentRequest,
    user=Depends(get_current_user)
):

    return submit_assessment(data)