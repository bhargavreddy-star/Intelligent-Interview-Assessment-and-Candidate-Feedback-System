from database.db import db
from models.career_model import create_career

career_collection = db["career_details"]


def save_career(data):

    user_email = data.user_email.strip().lower()
    job_role = data.job_role.strip()
    description = data.description.strip()
    interview_time = data.interview_time.strip()

    if not user_email:
        return {
            "success": False,
            "message": "User email is required"
        }

    if not job_role:
        return {
            "success": False,
            "message": "Job role is required"
        }

    if not description:
        return {
            "success": False,
            "message": "Description is required"
        }

    if not interview_time:
        return {
            "success": False,
            "message": "Interview time is required"
        }

    career = create_career(
        user_email,
        job_role,
        description,
        interview_time
    )

    existing_career = career_collection.find_one(
        {
            "user_email": user_email
        }
    )

    if existing_career:

        career_collection.update_one(
            {
                "user_email": user_email
            },
            {
                "$set": {
                    "job_role": job_role,
                    "description": description,
                    "interview_time": interview_time
                }
            }
        )

        return {
            "success": True,
            "message": "Career details updated successfully"
        }

    career_collection.insert_one(
        career
    )

    return {
        "success": True,
        "message": "Career details saved successfully"
    }