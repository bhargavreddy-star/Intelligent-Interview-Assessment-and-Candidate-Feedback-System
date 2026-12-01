from database.db import db

from models.topic_assessment_model import (
    create_topic_assessment
)

from services.ai_service import (
    ask_gemini
)

collection = db["topic_assessments"]


def submit_topic_assessment(data):

    if data.score < 0 or data.score > 10:
        return {
            "success": False,
            "message": "Score must be between 0 and 10"
        }

    percentage = (data.score / 10) * 100

    existing_assessment = collection.find_one(
        {
            "user_email": data.user_email,
            "topic": data.topic,
            "score": data.score
        }
    )

    if existing_assessment:
        return {
            "success": False,
            "message": "Assessment already submitted"
        }

    if percentage >= 80:

        status = "Pass"
        weak_areas = []

    else:

        status = "Fail"

        prompt = f"""
        A student scored {data.score}/10
        in the topic {data.topic}.

        Identify the weak areas.

        Rules:
        - Return only weak areas
        - One weak area per line
        - Maximum 5 weak areas
        - No numbering
        - No explanations
        """

        ai_response = ask_gemini(prompt)

        if not ai_response:
            return {
                "success": False,
                "message": "AI did not return a response"
            }

        if ai_response.startswith("AI Error"):
            return {
                "success": False,
                "message": ai_response
            }

        weak_areas = []

        for area in ai_response.split("\n"):

            area = area.strip()

            if not area:
                continue

            weak_areas.append(area)

    assessment = create_topic_assessment(
        data.user_email,
        data.topic,
        data.score,
        percentage,
        status,
        weak_areas
    )

    collection.insert_one(
        assessment
    )

    return {
        "success": True,
        "percentage": percentage,
        "status": status,
        "weak_areas": weak_areas
    }