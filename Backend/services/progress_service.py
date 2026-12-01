from database.db import db

progress_collection = db["user_progress"]
courses_collection = db["courses"]


# ==========================
# START LEARNING
# ==========================

def start_learning(data):

    course = courses_collection.find_one(
        {
            "user_email": data.user_email,
            "role": data.role
        }
    )

    if not course:
        return {
            "success": False,
            "message": "Course not found"
        }

    topics = course.get("topics", [])

    if not topics:
        return {
            "success": False,
            "message": "No topics found in course"
        }

    existing_progress = progress_collection.find_one(
        {
            "user_email": data.user_email
        }
    )

    if existing_progress:

        completed_topics = existing_progress.get(
            "completed_topics",
            []
        )

        total_topics = len(topics)

        progress_percent = round(
            (len(completed_topics) / total_topics) * 100,
            2
        )

        return {
            "success": True,
            "current_topic":
                existing_progress.get(
                    "current_topic"
                ),
            "completed_topics":
                completed_topics,
            "status":
                existing_progress.get(
                    "status",
                    "in_progress"
                ),
            "progress_percent":
                progress_percent
        }

    first_topic = topics[0]

    progress = {
        "user_email": data.user_email,
        "role": data.role,
        "current_topic": first_topic,
        "current_topic_index": 0,
        "completed_topics": [],
        "status": "in_progress"
    }

    progress_collection.insert_one(
        progress
    )

    return {
        "success": True,
        "current_topic": first_topic,
        "completed_topics": [],
        "progress_percent": 0
    }


# ==========================
# GET CURRENT TOPIC
# ==========================

def get_current_topic(email):

    progress = progress_collection.find_one(
        {
            "user_email": email
        }
    )

    if not progress:
        return {
            "success": False,
            "message": "Progress not found"
        }

    course = courses_collection.find_one(
        {
            "user_email": email,
            "role": progress.get("role")
        }
    )

    total_topics = len(
        course.get("topics", [])
    ) if course else 0

    completed_topics = progress.get(
        "completed_topics",
        []
    )

    progress_percent = 0

    if total_topics > 0:
        progress_percent = round(
            (len(completed_topics) / total_topics) * 100,
            2
        )

    return {
        "success": True,
        "current_topic":
            progress.get(
                "current_topic"
            ),
        "completed_topics":
            completed_topics,
        "completed_count":
            len(completed_topics),
        "total_topics":
            total_topics,
        "progress_percent":
            progress_percent,
        "status":
            progress.get(
                "status",
                "in_progress"
            )
    }


# ==========================
# COMPLETE TOPIC
# ==========================

def complete_topic(data):

    progress = progress_collection.find_one(
        {
            "user_email": data.user_email
        }
    )

    if not progress:
        return {
            "success": False,
            "message": "Progress not found"
        }

    course = courses_collection.find_one(
        {
            "user_email": data.user_email,
            "role": progress.get("role")
        }
    )

    if not course:
        return {
            "success": False,
            "message": "Course not found"
        }

    topics = course.get(
        "topics",
        []
    )

    if not topics:
        return {
            "success": False,
            "message": "No topics available"
        }

    current_index = progress.get(
        "current_topic_index",
        0
    )

    completed_topics = progress.get(
        "completed_topics",
        []
    )

    current_topic = progress.get(
        "current_topic"
    )

    if (
        current_topic and
        current_topic not in completed_topics
    ):
        completed_topics.append(
            current_topic
        )

    if hasattr(data, "topic_id") and data.topic_id and data.topic_id not in completed_topics:
        completed_topics.append(data.topic_id)

    next_index = current_index + 1

    # ==========================
    # COURSE COMPLETED
    # ==========================

    if next_index >= len(topics):

        progress_collection.update_one(
            {
                "user_email":
                    data.user_email
            },
            {
                "$set": {
                    "completed_topics":
                        completed_topics,
                    "status":
                        "completed",
                    "current_topic":
                        None
                }
            }
        )

        return {
            "success": True,
            "message":
                "Course Completed",
            "completed_topics":
                completed_topics,
            "completed_count":
                len(completed_topics),
            "total_topics":
                len(topics),
            "progress_percent":
                100
        }

    # ==========================
    # MOVE TO NEXT TOPIC
    # ==========================

    next_topic = topics[next_index]

    progress_collection.update_one(
        {
            "user_email":
                data.user_email
        },
        {
            "$set": {
                "completed_topics":
                    completed_topics,
                "current_topic":
                    next_topic,
                "current_topic_index":
                    next_index,
                "status":
                    "in_progress"
            }
        }
    )

    progress_percent = round(
        (len(completed_topics) / len(topics)) * 100,
        2
    )

    return {
        "success": True,
        "next_topic": next_topic,
        "completed_topics":
            completed_topics,
        "completed_count":
            len(completed_topics),
        "total_topics":
            len(topics),
        "progress_percent":
            progress_percent
    }