from fastapi import APIRouter, Depends

from schemas.interview_schema import (
    InterviewStartRequest,
    InterviewAnswerRequest
)

from services.interview_service import (
    start_interview,
    submit_answer
)

from dependencies.auth_dependency import (
    get_current_user
)

router = APIRouter(
    prefix="/interview",
    tags=["Interview"]
)


@router.post("/start")
def start(
    user=Depends(get_current_user)
):

    data = InterviewStartRequest(
        user_email=user["email"]
    )

    return start_interview(data)


@router.post("/answer")
def answer(
    data: InterviewAnswerRequest,
    user=Depends(get_current_user)
):

    return submit_answer(data)