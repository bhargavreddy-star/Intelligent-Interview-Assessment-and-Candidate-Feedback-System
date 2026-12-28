from database.db import db

from models.topic_assessment_model import (
    create_topic_assessment
)

from services.ai_service import (
    ask_gemini
)
from services.ai_validation import (
    TOPIC_WEAK_AREAS_SCHEMA,
    generate_validated_json,
    validate_topic_weak_areas,
)
from services.ollama_service import get_task_timeout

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
        A student scored {data.score}/10 in the topic {data.topic}.

        Identify 1 to 5 concise, distinct weak areas relevant to {data.topic}.

        Return ONLY valid JSON matching this schema:
        {{
          "weak_areas": [
            "Weak area 1",
            "Weak area 2"
          ]
        }}

        Rules:
        - Minimum 1 item, maximum 5 items in weak_areas
        - Short concise concept phrases only
        - No numbering or bullet symbols
        - No duplicates
        - No explanations or paragraphs
        """

        parsed, error_msg, _is_json_err, _raw = generate_validated_json(
            ask_gemini,
            prompt,
            validator=validate_topic_weak_areas,
            temperature=0.2,
            max_tokens=200,
            num_ctx=4096,
            response_format=TOPIC_WEAK_AREAS_SCHEMA,
            timeout=get_task_timeout("topic_weak_areas"),
        )

        if error_msg:
            if error_msg == "AI did not return a response" or error_msg.startswith("AI Error"):
                return {
                    "success": False,
                    "message": error_msg
                }
            return {
                "success": False,
                "message": f"AI returned invalid weak areas: {error_msg}"
            }

        weak_areas = [item.strip() for item in parsed["weak_areas"]]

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