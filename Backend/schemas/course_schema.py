from pydantic import BaseModel


class CourseRequest(BaseModel):
    user_email: str | None = None
    role: str
    force_retry: bool = False


class TopicContentRequest(BaseModel):
    topic: str