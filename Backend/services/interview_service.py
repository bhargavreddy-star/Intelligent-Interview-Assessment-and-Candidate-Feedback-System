from bson import ObjectId
from database.db import db
from models.interview_model import create_interview_session
from services.ai_service import ask_gemini

import json
import re
from datetime import datetime


career_collection = db["career_details"]
assessment_collection = db["assessments"]
interview_collection = db["interviews"]


# ======================================================
# START INTERVIEW
# ======================================================

def start_interview(data):

    career = career_collection.find_one(
        {
            "user_email": data.user_email
        }
    )

    if not career:

        return {
            "success": False,
            "message": "Career not found"
        }

    role = career.get("job_role")

    if not role:

        return {
            "success": False,
            "message": "Job role not found"
        }

    assessment = assessment_collection.find_one(
        {
            "user_email": data.user_email
        }
    )

    level = "Beginner"

    if assessment:

        level = assessment.get(
            "level",
            "Beginner"
        )

    prompt = f"""
Generate ONE interview question.

Role:
{role}

Difficulty:
{level}

Rules:

- Only one question
- No numbering
- No explanation
- Maximum two lines
- Practical interview question
"""

    question = ask_gemini(prompt)

    if not question:

        return {
            "success": False,
            "message": "AI failed"
        }

    if question.startswith("AI Error"):

        return {
            "success": False,
            "message": question
        }

    interview = create_interview_session(

        data.user_email,

        role,

        level,

        question.strip()

    )

    result = interview_collection.insert_one(
        interview
    )

    return {

        "success": True,

        "interview_id": str(
            result.inserted_id
        ),

        "role": role,

        "level": level,

        "question": question.strip()

    }


# ======================================================
# NEXT QUESTION
# ======================================================

def generate_question(

    role,

    level,

    previous_questions

):

    previous = ""

    if previous_questions:

        previous = "\n".join(previous_questions)

    prompt = f"""
Generate ONE interview question.

Role:
{role}

Difficulty:
{level}

Already Asked:

{previous}

Rules:

- Generate one new question
- Never repeat previous questions
- No numbering
- Maximum two lines
"""

    question = ask_gemini(prompt)

    if question.startswith("AI Error"):

        return None

    return question.strip()

# ======================================================
# SUBMIT ANSWER
# ======================================================

def submit_answer(data):

    interview = interview_collection.find_one(
        {
            "_id": ObjectId(data.interview_id)
        }
    )

    if not interview:

        return {
            "success": False,
            "message": "Interview not found"
        }

    current_index = interview["current_question"]

    interview["questions"][current_index]["answer"] = data.answer

    role = interview["role"]

    level = interview["level"]

    questions_text = "\n\n".join(

        [

            f"Q{i+1}: {q['question']}\nA{i+1}: {q.get('answer','')}"

            for i, q in enumerate(interview["questions"])

        ]

    )

    prompt = f"""
You are a senior technical interviewer.

Candidate Role:
{role}

Difficulty:
{level}

Interview Conversation:

{questions_text}

Evaluate ONLY the CURRENT answer.

Return ONLY valid JSON.

{{
    "overall":0,
    "technical":0,
    "communication":0,
    "confidence":0,
    "problem_solving":0,

    "feedback":"",

    "strengths":[
        "",
        "",
        ""
    ],

    "weaknesses":[
        "",
        "",
        ""
    ],

    "recommendation":"",

    "next_steps":[
        "",
        "",
        ""
    ]
}}

Rules:

Overall:
0-10

All remaining scores:
0-100

Exactly 3 strengths

Exactly 3 weaknesses

Exactly 3 next_steps

Return JSON only.
"""

    evaluation = ask_gemini(prompt)

    if evaluation.startswith("AI Error"):

        return {

            "success": False,

            "message": evaluation

        }

    print("\n========== AI RAW ==========")
    print(evaluation)
    print("============================\n")

    cleaned = evaluation.strip()

    cleaned = re.sub(

        r"^```json",

        "",

        cleaned,

        flags=re.IGNORECASE

    )

    cleaned = re.sub(

        r"^```",

        "",

        cleaned

    )

    cleaned = re.sub(

        r"```$",

        "",

        cleaned

    )

    cleaned = cleaned.strip()

    try:

        ai = json.loads(cleaned)

    except Exception as e:

        print("JSON ERROR =", e)

        print(cleaned)

        return {

            "success": False,

            "message": "AI returned invalid JSON."

        }

    interview["questions"][current_index]["score"] = ai["overall"]

    interview["questions"][current_index]["feedback"] = ai["feedback"]

    interview_collection.update_one(

        {

            "_id": interview["_id"]

        },

        {

            "$set": {

                "questions": interview["questions"]

            }

        }

    )

    total_questions = interview["total_questions"]

    current_index += 1

    # ============================================
    # INTERVIEW COMPLETED
    # ============================================

    if current_index >= total_questions:

        completed_at = datetime.utcnow()

        duration = int(
            (
                completed_at -
                interview["started_at"]
            ).total_seconds()
        )

        interview_collection.update_one(

            {
                "_id": interview["_id"]
            },

            {

                "$set": {

                    "status": "completed",

                    "completed_at": completed_at,

                    "duration": duration,

                    "overall_score": ai["overall"],

                    "technical_score": ai["technical"],

                    "communication_score": ai["communication"],

                    "confidence_score": ai["confidence"],

                    "problem_solving_score": ai["problem_solving"],

                    "summary": {

                        "feedback": ai["feedback"],

                        "strengths": ai["strengths"],

                        "weaknesses": ai["weaknesses"],

                        "recommendation": ai["recommendation"],

                        "next_steps": ai["next_steps"]

                    }

                }

            }

        )

        return {

            "success": True,

            "completed": True,

            "overall_score": ai["overall"],

            "technical_score": ai["technical"],

            "communication_score": ai["communication"],

            "confidence_score": ai["confidence"],

            "problem_solving_score": ai["problem_solving"],

            "feedback": ai["feedback"],

            "strengths": ai["strengths"],

            "weaknesses": ai["weaknesses"],

            "recommendation": ai["recommendation"],

            "next_steps": ai["next_steps"],

            "duration": duration

        }

    # ============================================
    # GENERATE NEXT QUESTION
    # ============================================

    previous_questions = [

        q["question"]

        for q in interview["questions"]

    ]

    next_question = generate_question(

        interview["role"],

        interview["level"],

        previous_questions

    )

    if not next_question:

        return {

            "success": False,

            "message": "Failed to generate next question."

        }

    interview["questions"].append(

        {

            "id": current_index + 1,

            "question": next_question,

            "answer": "",

            "score": 0,

            "feedback": ""

        }

    )

    interview_collection.update_one(

        {

            "_id": interview["_id"]

        },

        {

            "$set": {

                "questions": interview["questions"],

                "current_question": current_index

            }

        }

    )

    return {

        "success": True,

        "completed": False,

        "question": next_question,

        "question_number": current_index + 1,

        "overall_score": ai["overall"],

        "feedback": ai["feedback"]

    }