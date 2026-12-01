from database.db import db
from datetime import datetime

assessment_collection = db["assessments"]
progress_collection = db["user_progress"]
interview_collection = db["interviews"]
courses_collection = db["courses"]
career_collection = db["career_details"]


def get_analytics(data):

    # =====================================
    # CAREER
    # =====================================

    career = career_collection.find_one(
        {
            "user_email": data.user_email
        }
    )

    if not career:

        return {
            "success": False,
            "message": "Career details not found"
        }

    job_role = career.get(
        "job_role",
        ""
    )

    description = career.get(
        "description",
        ""
    )

    interview_time = int(
        career.get(
            "interview_time",
            0
        )
    )

    # =====================================
    # ASSESSMENT
    # =====================================

    assessment = assessment_collection.find_one(
        {
            "user_email": data.user_email
        },
        sort=[
            (
                "created_at",
                -1
            )
        ]
    )

    assessment_level = "Not Assessed"

    assessment_score = 0

    if assessment:

        assessment_level = assessment.get(
            "level",
            "Not Assessed"
        )

        assessment_score = assessment.get(
            "score",
            0
        )

    # =====================================
    # COURSE
    # =====================================

    course = courses_collection.find_one(
        {
            "user_email": data.user_email
        }
    )

    total_topics = 0

    topics = []

    if course:

        topics = course.get(
            "topics",
            []
        )

        total_topics = len(
            topics
        )

    # =====================================
    # PROGRESS
    # =====================================

    progress = progress_collection.find_one(
        {
            "user_email": data.user_email
        }
    )

    current_topic = None

    completed_topics = []

    completed_count = 0

    progress_percent = 0

    course_status = "not_started"

    if progress:

        current_topic = progress.get(
            "current_topic"
        )

        completed_topics = progress.get(
            "completed_topics",
            []
        )

        completed_count = len(
            completed_topics
        )

        course_status = progress.get(
            "status",
            "in_progress"
        )

        if total_topics > 0:

            progress_percent = round(

                (
                    completed_count /
                    total_topics
                ) * 100,

                2

            )

    # =====================================
    # INTERVIEWS
    # =====================================

    interviews = list(

        interview_collection.find(

            {
                "user_email": data.user_email
            }

        )

    )

    total_interviews = len(
        interviews
    )

    latest_score = 0

    average_score = 0

    highest_score = 0

    lowest_score = 0

    technical_average = 0

    communication_average = 0

    confidence_average = 0

    problem_solving_average = 0

    interview_history = []
    if total_interviews > 0:

        latest_score = interviews[-1].get(
            "overall_score",
            0
        )

        scores = []

        technical_scores = []

        communication_scores = []

        confidence_scores = []

        problem_scores = []

        for interview in interviews:

            overall = interview.get(
                "overall_score",
                0
            )

            technical = interview.get(
                "technical_score",
                0
            )

            communication = interview.get(
                "communication_score",
                0
            )

            confidence = interview.get(
                "confidence_score",
                0
            )

            problem = interview.get(
                "problem_solving_score",
                0
            )

            scores.append(
                overall
            )

            technical_scores.append(
                technical
            )

            communication_scores.append(
                communication
            )

            confidence_scores.append(
                confidence
            )

            problem_scores.append(
                problem
            )

            created = interview.get(
                "completed_at"
            )

            if created:

                date = created.strftime(
                    "%d %b"
                )

            else:

                date = ""

            interview_history.append(

                {

                    "date":
                        date,

                    "overall":
                        overall,

                    "technical":
                        technical,

                    "communication":
                        communication,

                    "confidence":
                        confidence,

                    "problem_solving":
                        problem

                }

            )

        average_score = round(

            sum(scores) /

            len(scores),

            2

        )

        highest_score = max(
            scores
        )

        lowest_score = min(
            scores
        )

        technical_average = round(

            sum(
                technical_scores
            ) /

            len(
                technical_scores
            ),

            2

        )

        communication_average = round(

            sum(
                communication_scores
            ) /

            len(
                communication_scores
            ),

            2

        )

        confidence_average = round(

            sum(
                confidence_scores
            ) /

            len(
                confidence_scores
            ),

            2

        )

        problem_solving_average = round(

            sum(
                problem_scores
            ) /

            len(
                problem_scores
            ),

            2

        )

    # =====================================
    # GAMIFICATION
    # =====================================

    xp = (

        completed_count * 20

        +

        total_interviews * 30

        +

        assessment_score * 10

    )

    readiness = round(

        (

            assessment_score * 5

            +

            average_score

        ) / 2,

        2

    )


    # =====================================
    # FINAL RESPONSE
    # =====================================

    return {

        "success": True,

        "career": {

            "role": job_role,

            "description": description,

            "interview_time": interview_time

        },

        "assessment": {

            "level": assessment_level,

            "score": assessment_score

        },

        "course": {

            "current_topic": current_topic,

            "completed_topics": completed_topics,

            "completed_count": completed_count,

            "total_topics": total_topics,

            "progress_percent": progress_percent,

            "status": course_status,

            "completed": (
                course_status == "completed"
            )

        },

        "interviews": {

            "count": total_interviews,

            "latest_score": latest_score,

            "average_score": average_score,

            "highest_score": highest_score,

            "lowest_score": lowest_score,

            "technical_average": technical_average,

            "communication_average": communication_average,

            "confidence_average": confidence_average,

            "problem_solving_average": problem_solving_average,

            "history": interview_history

        },

        "gamification": {

            "xp": xp,

            "readiness": readiness

        }

    }