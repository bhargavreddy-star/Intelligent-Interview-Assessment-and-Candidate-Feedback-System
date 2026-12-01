from fastapi import APIRouter, Depends

from schemas.auth_schema import (
    SignupRequest,
    LoginRequest,
    UpdateProfileRequest
)
from services.auth_service import (
    signup_user,
    login_user,
    update_user_profile
)
from dependencies.auth_dependency import get_current_user

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

@router.post("/signup")
def signup(data: SignupRequest):
    return signup_user(data)

@router.post("/login")
def login(data: LoginRequest):
    return login_user(data)

@router.post("/update-profile")
def update_profile(
    data: UpdateProfileRequest,
    user=Depends(get_current_user)
):
    return update_user_profile(data)