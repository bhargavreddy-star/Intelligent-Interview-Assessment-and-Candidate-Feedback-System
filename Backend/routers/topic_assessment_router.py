from fastapi import (
    APIRouter,
    Depends
)

from schemas.topic_assessment_schema import (
    TopicAssessmentRequest
)

from services.topic_assessment_service import (
    submit_topic_assessment
)

from dependencies.auth_dependency import (
    get_current_user
)

router = APIRouter(
    prefix="/topic-assessment",
    tags=["Topic Assessment"]
)


@router.post("/submit")
def submit(
    data: TopicAssessmentRequest,
    user=Depends(get_current_user)
):

    return submit_topic_assessment(data)