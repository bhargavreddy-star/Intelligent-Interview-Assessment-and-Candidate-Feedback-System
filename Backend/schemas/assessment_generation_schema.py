from pydantic import BaseModel


class AssessmentGenerationRequest(BaseModel):
    role: str
    description: str