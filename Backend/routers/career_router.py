from fastapi import (
    APIRouter,
    Depends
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

    return save_career(data)