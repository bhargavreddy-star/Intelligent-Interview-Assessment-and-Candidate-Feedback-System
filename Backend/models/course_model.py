from datetime import datetime

def create_course(
    user_email,
    role,
    topics
):
    return {
        "user_email": user_email,
        "role": role,
        "topics": topics,
        "created_at": datetime.utcnow()
    }