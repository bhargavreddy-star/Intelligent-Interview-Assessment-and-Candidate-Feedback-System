from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from schemas.assessment_generation_schema import (
    AssessmentGenerationRequest
)

from services.assessment_generation_service import (
    generate_assessment_questions
)
from utils.jwt_handler import verify_token

router = APIRouter(
    prefix="/assessment",
    tags=["Assessment"]
)

_optional_bearer = HTTPBearer(auto_error=False)


def _optional_student_email(
    credentials: HTTPAuthorizationCredentials | None = Depends(_optional_bearer),
) -> str | None:
    if not credentials or not credentials.credentials:
        return None
    payload = verify_token(credentials.credentials)
    if not payload:
        return None
    email = (payload.get("email") or "").strip().lower()
    return email or None


@router.post("/generate")
def generate_questions(
    data: AssessmentGenerationRequest,
    student_email: str | None = Depends(_optional_student_email),
):
    resolved_email = student_email if isinstance(student_email, str) else None
    return generate_assessment_questions(data, user_email=resolved_email)