from database.db import db

from models.assessment_model import (
    create_assessment
)

assessment_collection = db["assessments"]


def submit_assessment(data):

    assessment = create_assessment(
        data.user_email,
        data.score,
        data.level
    )

    assessment_collection.update_one(
        {
            "user_email": data.user_email
        },
        {
            "$set": assessment
        },
        upsert=True
    )

    return {
        "success": True,
        "level": data.level,
        "score": data.score
    }