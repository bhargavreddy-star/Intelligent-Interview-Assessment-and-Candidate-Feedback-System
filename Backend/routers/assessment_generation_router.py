from fastapi import APIRouter

from schemas.assessment_generation_schema import (
    AssessmentGenerationRequest
)

from services.assessment_generation_service import (
    generate_assessment_questions
)

router = APIRouter(
    prefix="/assessment",
    tags=["Assessment"]
)


@router.post("/generate")
def generate_questions(
    data: AssessmentGenerationRequest
):

    return generate_assessment_questions(data)