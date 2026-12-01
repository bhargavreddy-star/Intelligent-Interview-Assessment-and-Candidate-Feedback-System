from pydantic import BaseModel


class UpdateProfileRequest(BaseModel):
    name: str
    phone: str
    profile_pic: str