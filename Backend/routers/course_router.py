from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from schemas.course_schema import (
    CourseRequest,
    TopicContentRequest,
)

from dependencies.auth_dependency import (
    get_current_user,
)

from services.course_service import (
    generate_topic_content,
    get_course_generation_status,
    get_user_course,
    start_background_course_generation,
)

router = APIRouter(
    prefix="/course",
    tags=["Course"]
)


@router.post("/generate")
def generate(
    data: CourseRequest,
    user=Depends(get_current_user)
):
    auth_email = (user.get("email") or "").strip().lower()
    if not auth_email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )
    supplied_email = (data.user_email or "").strip().lower()
    if supplied_email and supplied_email != auth_email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot trigger course generation for another user.",
        )

    return start_background_course_generation(
        auth_email,
        data.role,
        force_retry=data.force_retry,
    )


@router.get("/status")
def get_status(
    user=Depends(get_current_user)
):
    return get_course_generation_status(
        user["email"].strip().lower()
    )


@router.get("/user")
def get_course(
    user=Depends(get_current_user)
):

    return get_user_course(
        user["email"].strip().lower()
    )


@router.post("/topic-content")
def topic_content(
    data: TopicContentRequest
):

    return generate_topic_content(
        data
    )