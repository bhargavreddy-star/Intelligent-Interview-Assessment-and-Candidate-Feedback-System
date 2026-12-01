from datetime import datetime

def create_assessment(
    user_email,
    score,
    level
):
    return {
        "user_email": user_email,
        "score": score,
        "level": level,
        "created_at": datetime.utcnow()
    }