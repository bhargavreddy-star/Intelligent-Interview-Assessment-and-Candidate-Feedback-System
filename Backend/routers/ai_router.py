from fastapi import APIRouter

from services.gemini_service import (
    ask_gemini
)

router = APIRouter(
    prefix="/ai",
    tags=["AI"]
)


@router.get("/test")
def test_ai():

    answer = ask_gemini(
        "What is HTML?"
    )

    return {
        "response": answer
    }