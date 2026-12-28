import os

from fastapi import FastAPI

from database.db import db

from routers.auth_router import (
    router as auth_router
)

from routers.career_router import (
    router as career_router
)

from routers.assessment_router import (
    router as assessment_router
)

from routers.dashboard_router import (
    router as dashboard_router
)

from routers.course_router import (
    router as course_router
)

from routers.progress_router import (
    router as progress_router
)

from routers.topic_assessment_router import (
    router as topic_assessment_router
)

from routers.interview_router import (
    router as interview_router
)

from routers.analytics_router import (
    router as analytics_router
)

from routers.ai_router import (
    router as ai_router
)
from fastapi.middleware.cors import CORSMiddleware
from routers.forgot_password_router import router as forgot_router
from routers.assessment_generation_router import router as assessment_generation_router
from routers.profile_router import router as profile_router

app = FastAPI(
    title="AI Interview Assistant",
    version="1.0.0"
)

# Enable CORS for local development and optional Vercel frontend deployments
_default_cors_origins = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000",
]
_extra_cors_origins = [
    origin.strip().rstrip("/")
    for origin in (os.getenv("FRONTEND_CORS_ORIGINS") or "").split(",")
    if origin.strip()
]
_cors_origins = list(dict.fromkeys(_default_cors_origins + _extra_cors_origins))
_cors_origin_regex = (os.getenv("FRONTEND_CORS_ORIGIN_REGEX") or "").strip() or None

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=_cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(career_router)
app.include_router(assessment_router)
app.include_router(dashboard_router)
app.include_router(course_router)
app.include_router(progress_router)
app.include_router(topic_assessment_router)
app.include_router(interview_router)
app.include_router(analytics_router)
app.include_router(ai_router)
app.include_router(profile_router)
app.include_router(
    forgot_router
)
app.include_router(
    assessment_generation_router
)


@app.get("/")
def home():

    return {
        "project":
            "AI Interview Assistant",

        "version":
            "1.0.0",

        "status":
            "Running",

        "docs":
            "/docs"
    }


@app.get("/health")
def health():

    return {
        "status": "healthy"
    }


@app.get("/test-db")
def test_db():

    collections = db.list_collection_names()

    return {
        "status":
            "connected",

        "database":
            "ai_interview_assistant",

        "collections":
            collections
    }

@app.get("/db-info")
def db_info():
    return {
        "database_name": db.name,
        "collections": db.list_collection_names()
    }