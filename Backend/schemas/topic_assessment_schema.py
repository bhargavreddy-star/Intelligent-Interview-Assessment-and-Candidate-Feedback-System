from pydantic import BaseModel

class TopicAssessmentRequest(BaseModel):
    user_email: str
    topic: str
    score: int