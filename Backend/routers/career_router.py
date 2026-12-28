from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from schemas.career_schema import (
    CareerRequest
)

from services.career_service import (
    save_career
)

from dependencies.auth_dependency import (
    get_current_user
)

router = APIRouter(
    prefix="/career",
    tags=["Career"]
)


@router.post("/save")
def save(
    data: CareerRequest,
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
            detail="Cannot save career for another user.",
        )

    return save_career(
        CareerRequest(
            user_email=auth_email,
            job_role=data.job_role,
            description=data.description,
            interview_time=data.interview_time,
        )
    )