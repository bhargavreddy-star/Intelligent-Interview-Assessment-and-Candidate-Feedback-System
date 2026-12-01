# routers/forgot_password_router.py

from fastapi import APIRouter

from schemas.forgot_password_schema import (
    ForgotPasswordRequest,
    VerifyOTPRequest,
    ResetPasswordRequest
)

from services.forgot_password_service import (
    send_otp,
    verify_otp,
    reset_password
)

router = APIRouter(
    prefix="/forgot-password",
    tags=["Forgot Password"]
)


@router.post("/send-otp")
def send(data: ForgotPasswordRequest):

    return send_otp(
        data.email
    )


@router.post("/verify-otp")
def verify(data: VerifyOTPRequest):

    return verify_otp(
        data.email,
        data.otp
    )


@router.post("/reset")
def reset(
    data: ResetPasswordRequest
):

    return reset_password(
        data.email,
        data.new_password
    )