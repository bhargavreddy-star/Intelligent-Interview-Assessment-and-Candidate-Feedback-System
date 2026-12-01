from datetime import datetime


def create_interview_session(
    user_email,
    role,
    level,
    first_question
):

    return {

        "user_email": user_email,

        "role": role,

        "level": level,

        "status": "started",

        "started_at": datetime.utcnow(),

        "completed_at": None,

        "current_question": 0,

        "total_questions": 10,

        "questions": [

            {

                "id": 1,

                "question": first_question,

                "answer": "",

                "score": 0,

                "feedback": ""

            }

        ],

        "overall_score": 0,

        "technical_score": 0,

        "communication_score": 0,

        "confidence_score": 0,

        "problem_solving_score": 0,

        "duration": 0,

        "summary": {}

    }