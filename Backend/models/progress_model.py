from datetime import datetime

def create_progress(
    user_email,
    role,
    current_topic
):
    return {
        "user_email": user_email,
        "role": role,
        "current_topic": current_topic,
        "current_topic_index": 0,
        "completed_topics": [],
        "created_at": datetime.utcnow()
    }