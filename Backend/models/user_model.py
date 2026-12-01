from datetime import datetime


def create_user(
    name,
    email,
    mobile,
    password
):
    return {
        "name": name,
        "email": email,
        "mobile": mobile,
        "password": password,
        "created_at": datetime.utcnow()
    }