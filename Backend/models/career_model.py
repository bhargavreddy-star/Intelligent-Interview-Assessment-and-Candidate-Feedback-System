from datetime import datetime

def create_career(
    user_email,
    job_role,
    description,
    interview_time
):
    return {
        "user_email": user_email,
        "job_role": job_role,
        "description": description,
        "interview_time": interview_time,
        "created_at": datetime.utcnow()
    }