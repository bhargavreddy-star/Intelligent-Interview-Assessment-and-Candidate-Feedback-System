from database.db import db

from models.user_model import create_user

from utils.password import (
    hash_password,
    verify_password
)

from utils.jwt_handler import (
    create_access_token
)

import re

users_collection = db["users"]


def signup_user(data):

    name = data.name.strip()
    email = data.email.strip().lower()
    mobile = data.mobile.strip()
    password = data.password.strip()

    if not name:
        return {
            "success": False,
            "message": "Name is required"
        }

    email_pattern = r"^[\w\.-]+@[\w\.-]+\.\w+$"

    if not re.match(
        email_pattern,
        email
    ):
        return {
            "success": False,
            "message": "Invalid email format"
        }

    if not mobile.isdigit():
        return {
            "success": False,
            "message": "Mobile number must contain only digits"
        }

    if len(mobile) != 10:
        return {
            "success": False,
            "message": "Mobile number must be 10 digits"
        }

    if len(password) < 6:
        return {
            "success": False,
            "message": "Password must be at least 6 characters"
        }

    existing_user = users_collection.find_one(
        {
            "$or": [
                {"email": email},
                {"mobile": mobile}
            ]
        }
    )

    if existing_user:
        return {
            "success": False,
            "message": "User already exists"
        }

    hashed_password = hash_password(
        password
    )

    user = create_user(
        name,
        email,
        mobile,
        hashed_password
    )

    print("CREATING USER =", email)

    users_collection.insert_one(
        user
    )

    print("USER INSERTED =", email)

    return {
        "success": True,
        "message": "User created successfully"
    }


def login_user(data):

    username = data.username.strip()
    password = data.password.strip()

    if not username:
        return {
            "success": False,
            "message": "Email or mobile number is required"
        }

    if not password:
        return {
            "success": False,
            "message": "Password is required"
        }

    user = users_collection.find_one(
        {
            "$or": [
                {"email": username.lower()},
                {"mobile": username}
            ]
        }
    )

    if not user:
        return {
            "success": False,
            "message": "User not found"
        }

    if not verify_password(
        password,
        user["password"]
    ):
        return {
            "success": False,
            "message": "Invalid password"
        }
    
    print(
        "LOGIN USER =",
        user["email"]
    )

    token = create_access_token(
        {
            "email": user["email"]
        }
    )

    return {
        "success": True,
        "message": "Login successful",
        "token": token,
        "user": {
            "name": user["name"],
            "email": user["email"],
            "mobile": user.get("mobile", ""),
            "profilePic": user.get("profile_pic", "")
        }
    }


def update_user_profile(data):
    name = data.name.strip()
    email = data.email.strip().lower()
    phone = data.phone.strip()
    profile_pic = data.profile_pic.strip()

    if not name:
        return {
            "success": False,
            "message": "Name is required"
        }

    user = users_collection.find_one({"email": email})
    if not user:
        return {
            "success": False,
            "message": "User not found"
        }

    users_collection.update_one(
        {"email": email},
        {
            "$set": {
                "name": name,
                "mobile": phone,
                "profile_pic": profile_pic
            }
        }
    )

    return {
        "success": True,
        "message": "Profile updated successfully"
    }