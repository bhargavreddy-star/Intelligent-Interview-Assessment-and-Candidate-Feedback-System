from pydantic import BaseModel

class CareerRequest(BaseModel):
    user_email: str | None = None
    job_role: str
    description: str
    interview_time: str