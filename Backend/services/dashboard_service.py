from database.db import db

career_collection = db["career_details"]
assessment_collection = db["assessments"]
progress_collection = db["user_progress"]
courses_collection = db["courses"]
topic_assessment_collection = db["topic_assessments"]


def get_dashboard(email):

    career = career_collection.find_one(
        {
            "user_email": email
        }
    )

    if not career:
        return {
            "success": False,
            "message": "Career details not found"
        }

    assessment = assessment_collection.find_one(
        {
            "user_email": email
        },
        sort=[
            (
                "created_at",
                -1
            )
        ]
    )

    progress = progress_collection.find_one(
        {
            "user_email": email
        }
    )

    course = courses_collection.find_one(
        {
            "user_email": email
        }
    )

    latest_topic_assessment = topic_assessment_collection.find_one(
        {
            "user_email": email
        },
        sort=[
            (
                "created_at",
                -1
            )
        ]
    )

    interview_collection = db["interviews"]

    interviews = list(
        interview_collection.find(
            {
                "user_email": email
            }
        )
    )

    total_interviews = len(interviews)

    average_interview_score = 0
    latest_interview_score = 0

    if total_interviews > 0:

        total_score = sum(
            interview.get(
                "score",
                0
            )
            for interview in interviews
        )

        average_interview_score = round(
            total_score / total_interviews,
            2
        )

        latest_interview_score = interviews[-1].get(
            "score",
            0
        )

    completed_topics = []
    completed_count = 0
    total_topics = 0

    next_topic = None
    status = "not_started"
    progress_percent = 0

    weak_areas = []
    recommended_topic = None

    if latest_topic_assessment:

        weak_areas = latest_topic_assessment.get(
            "weak_areas",
            []
        )

    if course:

        total_topics = sum(
            len(module.get("topics", []))
            for module in course.get("modules", [])
        )

    if progress:

        completed_topics = progress.get(
            "completed_topics",
            []
        )

        completed_count = len(
            completed_topics
        )

        next_topic = progress.get(
            "current_topic"
        )

        recommended_topic = next_topic

        status = progress.get(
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

    print("ASSESSMENT DATA =", assessment)

    return {
        "success": True,

        "role":
            career.get(
                "job_role"
            ),

        "description":
            career.get(
                "description"
            ),

        "interview_time":
            career.get(
                "interview_time"
            ),

        "level":
            assessment.get(
                "level"
            ) if assessment else "Not Assessed",

        "score":
            assessment.get(
                "score"
            ) if assessment else 0,

        "completed_topics":
            completed_topics,

        "completed_count":
            completed_count,

        "total_topics":
            total_topics,

        "progress_percent":
            progress_percent,

        "next_topic":
            next_topic,

        "status":
            status,

        "weak_areas":
            weak_areas,
        
        "total_interviews":
            total_interviews,

        "average_interview_score":
            average_interview_score,

        "latest_interview_score":
            latest_interview_score,

        "recommended_topic":
            recommended_topic
    }