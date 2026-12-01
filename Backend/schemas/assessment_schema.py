from pydantic import BaseModel

class AssessmentRequest(BaseModel):
    user_email: str
    score: int
    level: str