from pydantic import BaseModel

class CourseRequest(BaseModel):
    user_email: str
    role: str

class TopicContentRequest(BaseModel):
    topic: str