# services/forgot_password_service.py

from database.db import db
from utils.password import hash_password
from services.email_service import (
    send_email_otp
)

from datetime import datetime, timedelta
import random

users_collection = db["users"]
otp_collection = db["password_otps"]


def send_otp(email):

    user = users_collection.find_one(
        {"email": email}
    )

    if not user:
        return {
            "success": False,
            "message": "User not found"
        }

    otp = str(
        random.randint(
            100000,
            999999
        )
    )

    otp_collection.update_one(
        {"email": email},
        {
            "$set": {
                "otp": otp,
                "expires_at":
                    datetime.utcnow()
                    + timedelta(minutes=5)
            }
        },
        upsert=True
    )

    print(f"\n============================================")
    print(f"[RECOVERY SERVICE] Generated OTP for {email} is: {otp}")
    print(f"============================================\n")

    email_sent = send_email_otp(
        email,
        otp
    )

    if not email_sent:
        return {
            "success": True,
            "message": "OTP generated! (Local testing fallback: Check the backend terminal console to copy your code)"
        }

    return {
        "success": True,
        "message": "OTP sent successfully"
    }


def verify_otp(email, otp):

    record = otp_collection.find_one(
        {"email": email}
    )

    if not record:
        return {
            "success": False,
            "message": "OTP not found"
        }

    if record["otp"] != otp:
        return {
            "success": False,
            "message": "Invalid OTP"
        }

    if datetime.utcnow() > record["expires_at"]:
        return {
            "success": False,
            "message": "OTP expired"
        }

    return {
        "success": True,
        "message": "OTP verified"
    }


def reset_password(
    email,
    new_password
):

    user = users_collection.find_one(
        {"email": email}
    )

    if not user:
        return {
            "success": False,
            "message": "User not found"
        }

    hashed_password = hash_password(
        new_password
    )

    users_collection.update_one(
        {"email": email},
        {
            "$set": {
                "password":
                    hashed_password
            }
        }
    )

    otp_collection.delete_one(
        {"email": email}
    )

    return {
        "success": True,
        "message":
            "Password updated"
    }