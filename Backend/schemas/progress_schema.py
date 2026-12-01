from pydantic import BaseModel
from typing import Optional


class ProgressStartRequest(BaseModel):
    user_email: str
    role: str


class ProgressCompleteRequest(BaseModel):
    user_email: str
    topic_id: Optional[str] = None