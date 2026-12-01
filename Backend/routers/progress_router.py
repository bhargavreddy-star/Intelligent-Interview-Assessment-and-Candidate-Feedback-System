from fastapi import (
    APIRouter,
    Depends
)

from schemas.progress_schema import (
    ProgressStartRequest,
    ProgressCompleteRequest
)

from services.progress_service import (
    start_learning,
    get_current_topic,
    complete_topic
)

from dependencies.auth_dependency import (
    get_current_user
)

router = APIRouter(
    prefix="/progress",
    tags=["Progress"]
)


@router.post("/start")
def start(
    data: ProgressStartRequest,
    user=Depends(get_current_user)
):

    return start_learning(data)


@router.get("/current/{email}")
def current(
    email: str,
    user=Depends(get_current_user)
):

    return get_current_topic(email)


@router.post("/complete")
def complete(
    data: ProgressCompleteRequest,
    user=Depends(get_current_user)
):

    return complete_topic(data)