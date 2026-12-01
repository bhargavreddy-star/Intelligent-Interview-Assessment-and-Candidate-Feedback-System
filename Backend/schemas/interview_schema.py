from pydantic import BaseModel


class InterviewStartRequest(BaseModel):
    user_email: str


class InterviewAnswerRequest(BaseModel):

    interview_id: str

    answer: str