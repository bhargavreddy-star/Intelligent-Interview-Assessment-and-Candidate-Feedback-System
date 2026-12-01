from datetime import datetime

def create_topic_assessment(
    user_email,
    topic,
    score,
    percentage,
    status,
    weak_areas
):
    return {
        "user_email": user_email,
        "topic": topic,
        "score": score,
        "percentage": percentage,
        "status": status,
        "weak_areas": weak_areas,
        "created_at": datetime.utcnow()
    }