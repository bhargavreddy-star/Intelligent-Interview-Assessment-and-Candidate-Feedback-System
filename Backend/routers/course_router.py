from fastapi import (
    APIRouter,
    Depends
)

from schemas.course_schema import (
    CourseRequest,
    TopicContentRequest
)

from services.course_service import (
    generate_course
)

from dependencies.auth_dependency import (
    get_current_user
)

from services.course_service import (
    generate_course,
    get_user_course,
    generate_topic_content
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

    return generate_course(data)


@router.get("/user")
def get_course(
    user=Depends(get_current_user)
):

    return get_user_course(
        user["email"]
    )


@router.post("/topic-content")
def topic_content(
    data: TopicContentRequest
):

    return generate_topic_content(
        data
    )