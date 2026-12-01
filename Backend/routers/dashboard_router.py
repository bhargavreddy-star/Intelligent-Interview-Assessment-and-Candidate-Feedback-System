from fastapi import (
    APIRouter,
    Depends
)

from services.dashboard_service import (
    get_dashboard
)

from dependencies.auth_dependency import (
    get_current_user
)

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"]
)


@router.get("/")
def dashboard(
    user=Depends(get_current_user)
):

    email = user["email"]

    print("JWT USER =", user)
    print("JWT EMAIL =", email)

    return get_dashboard(email)