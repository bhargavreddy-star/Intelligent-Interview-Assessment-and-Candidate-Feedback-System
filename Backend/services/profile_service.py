from datetime import datetime

from database.db import db

users_collection = db["users"]
career_collection = db["career_details"]
assessment_collection = db["assessments"]


# ==========================================
# BUILD PROFILE RESPONSE
# ==========================================

def build_profile(user, career, assessment):

    profile = {

        "success": True,

        "name": user.get(
            "name",
            ""
        ),

        "email": user.get(
            "email",
            ""
        ),

        "phone": user.get(
            "phone",
            ""
        ),

        "profile_pic": user.get(
            "profile_pic",
            ""
        ),

        "created_at": user.get(
            "created_at"
        ),

        "level": "Beginner",

        "career": "",

        "career_description": "",

        "interview_time": 30,

        "days_left": 30,

        "assessment_score": 0

    }

    if assessment:

        profile["level"] = assessment.get(
            "level",
            "Beginner"
        )

        profile["assessment_score"] = assessment.get(
            "score",
            0
        )

    if career:

        profile["career"] = career.get(
            "job_role",
            career.get(
                "role",
                ""
            )
        )

        profile["career_description"] = career.get(
            "description",
            ""
        )

        try:

            interview_time = int(

                career.get(
                    "interview_time",
                    30
                )

            )

        except:

            interview_time = 30

        profile["interview_time"] = interview_time

        profile["days_left"] = interview_time

    return profile


# ==========================================
# GET PROFILE
# ==========================================

def get_profile(user_email):

    user = users_collection.find_one(

        {
            "email": user_email
        }

    )

    if not user:

        return {

            "success": False,

            "message": "User not found"

        }

    career = career_collection.find_one(

        {
            "user_email": user_email
        }

    )

    assessment = assessment_collection.find_one(

        {
            "user_email": user_email
        }

    )

    return build_profile(

        user,

        career,

        assessment

    )

# ==========================================
# UPDATE PROFILE
# ==========================================

def update_profile(user_email, data):

    user = users_collection.find_one(
        {
            "email": user_email
        }
    )

    if not user:

        return {

            "success": False,

            "message": "User not found"

        }

    update_data = {}

    # =============================
    # NAME
    # =============================

    if data.name:

        update_data["name"] = data.name.strip()

    # =============================
    # PHONE
    # =============================

    if data.phone:

        update_data["phone"] = data.phone.strip()

    # =============================
    # PROFILE PICTURE
    # =============================

    if data.profile_pic:

        update_data["profile_pic"] = data.profile_pic

    update_data["updated_at"] = datetime.utcnow()

    users_collection.update_one(

        {
            "email": user_email
        },

        {
            "$set": update_data
        }

    )

    updated_user = users_collection.find_one(

        {
            "email": user_email
        }

    )

    career = career_collection.find_one(

        {
            "user_email": user_email
        }

    )

    assessment = assessment_collection.find_one(

        {
            "user_email": user_email
        }

    )

    profile = build_profile(

        updated_user,

        career,

        assessment

    )

    profile["message"] = "Profile updated successfully."

    return profile

# ==========================================
# CHECK PROFILE EXISTS
# ==========================================

def profile_exists(user_email):

    return users_collection.find_one(

        {
            "email": user_email
        }

    ) is not None


# ==========================================
# CREATE DEFAULT PROFILE
# ==========================================

def create_default_profile(user_email):

    if profile_exists(user_email):

        return

    users_collection.insert_one(

        {

            "email": user_email,

            "name": "",

            "phone": "",

            "profile_pic": "",

            "created_at": datetime.utcnow(),

            "updated_at": datetime.utcnow()

        }

    )


# ==========================================
# GET PROFILE SAFELY
# ==========================================

def get_or_create_profile(user_email):

    if not profile_exists(user_email):

        create_default_profile(user_email)

    return get_profile(user_email)