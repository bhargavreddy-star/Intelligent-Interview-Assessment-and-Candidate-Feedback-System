import os

from jose import jwt, JWTError
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv(
    "JWT_SECRET"
)

if not SECRET_KEY:
    raise ValueError(
        "JWT_SECRET not found in .env"
    )

ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv(
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        60
    )
)


# ==========================
# CREATE TOKEN
# ==========================

def create_access_token(data: dict):

    to_encode = data.copy()

    now = datetime.utcnow()

    expire = now + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    to_encode.update(
        {
            "iat": now,
            "exp": expire,
            "type": "access_token"
        }
    )

    encoded_jwt = jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return encoded_jwt


# ==========================
# VERIFY TOKEN
# ==========================

def verify_token(token: str):

    try:

        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        email = payload.get(
            "email"
        )

        token_type = payload.get(
            "type"
        )

        if not email:
            return None

        if token_type != "access_token":
            return None

        return payload

    except JWTError:

        return None

    except Exception:

        return None