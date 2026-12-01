from fastapi import APIRouter, Depends

from schemas.profile_schema import UpdateProfileRequest
from services.profile_service import (
    get_profile,
    update_profile,
)
from dependencies.auth_dependency import (
    get_current_user
)

router = APIRouter(
    prefix="/profile",
    tags=["Profile"]
)


# ==========================
# GET PROFILE
# ==========================

@router.get("/")
def profile(
    user=Depends(get_current_user)
):
    return get_profile(
        user["email"]
    )


# ==========================
# UPDATE PROFILE
# ==========================

@router.put("/update")
def update(
    data: UpdateProfileRequest,
    user=Depends(get_current_user)
):
    return update_profile(
        user["email"],
        data
    )