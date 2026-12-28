from bson import ObjectId
from database.db import db
from models.interview_model import create_interview_session
from services.ai_service import ask_gemini
from services.ai_validation import (
    INTERVIEW_EVAL_SCHEMA,
    INTERVIEW_QUESTION_SCHEMA,
    generate_validated_json,
    is_unrecoverable_ai_error,
    normalize_question_text,
    strip_markdown_fences,
    validate_interview_eval,
    validate_interview_question_payload,
)
from services.ollama_service import get_task_timeout

from datetime import datetime
import json
import re


career_collection = db["career_details"]
assessment_collection = db["assessments"]
interview_collection = db["interviews"]

_QUESTION_FOLLOWUP_ANGLES = (
    "explore a deeper implementation trade-off or failure mode of the candidate's previous answer",
    "test a completely different core technical concept required for the role",
    "ask a practical debugging, scalability, or edge-case scenario distinct from earlier questions",
)


def _sanitize_history_question(text: str) -> str:
    """Strip any stray whitespace or leaked rule/JSON fragments from stored question text."""
    if not isinstance(text, str):
        return ""
    cleaned_lines = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if re.match(r"^(rules\s*:|already\s+asked\s*:|weak\s+areas?\s*:|```|\{)", s, re.IGNORECASE):
            break
        cleaned_lines.append(s)
    return " ".join(cleaned_lines).strip()


def _generate_clean_interview_question(
    base_prompt: str,
    *,
    timeout: float,
    existing_questions: set[str] | None = None,
    max_attempts: int = 2,
    asked_list: list[str] | None = None,
) -> tuple[str | None, str | None]:
    """Call Ollama with INTERVIEW_QUESTION_SCHEMA, validate strictly, and retry boundedly."""
    rejected_norms: set[str] = set(existing_questions or set())
    rejected_phrases: list[str] = []
    current_prompt = base_prompt
    last_error: str | None = None

    for attempt in range(max_attempts):
        call_meta: dict = {}
        temperature = 0.2 if attempt == 0 else 0.45
        raw = ask_gemini(
            current_prompt,
            temperature=temperature,
            max_tokens=160,
            num_ctx=4096,
            top_p=0.9,
            response_format=INTERVIEW_QUESTION_SCHEMA,
            timeout=timeout,
            metadata_out=call_meta,
        )

        if not raw or not raw.strip():
            last_error = "AI failed"
            continue

        if raw.startswith("AI Error"):
            if is_unrecoverable_ai_error(raw):
                return None, raw
            last_error = raw
            continue

        if call_meta.get("done_reason") == "length":
            last_error = "Interview question output truncated (done_reason=length)."
            print(f"[Interview] Question attempt {attempt + 1} truncated (done_reason=length); retrying concisely.")
            current_prompt = (
                f"{base_prompt}\n\nIMPORTANT: Keep the question concise (<= 22 words), "
                'ending with ?, and output ONLY {"question": "..."}.'
            )
            continue

        try:
            parsed = json.loads(strip_markdown_fences(raw))
        except Exception as exc:
            last_error = f"Invalid JSON for interview question: {exc}"
            current_prompt = (
                f"{base_prompt}\n\nIMPORTANT: Return ONLY valid JSON matching "
                '{"question": "One complete interview question?"} with no extra text.'
            )
            continue

        clean_q, val_err = validate_interview_question_payload(
            parsed,
            existing_questions=rejected_norms,
        )
        if val_err is None and clean_q is not None:
            return clean_q, None

        last_error = val_err
        print(f"[Interview] Question attempt {attempt + 1} rejected: {val_err}")

        if isinstance(parsed, dict) and isinstance(parsed.get("question"), str):
            raw_q = parsed["question"].strip()
            norm_q = normalize_question_text(raw_q)
            if norm_q:
                rejected_norms.add(norm_q)
            if raw_q and raw_q not in rejected_phrases:
                rejected_phrases.append(raw_q[:90])

        if attempt + 1 < max_attempts:
            avoid_items = list(asked_list or []) + rejected_phrases
            avoid_hint = "; ".join(avoid_items[-5:])
            angle = _QUESTION_FOLLOWUP_ANGLES[attempt % len(_QUESTION_FOLLOWUP_ANGLES)]
            avoid_clause = f" Do NOT repeat or paraphrase: {avoid_hint}." if avoid_hint else ""
            current_prompt = (
                f"{base_prompt}\n\nIMPORTANT CORRECTION: Previous output was invalid ({val_err}). "
                f"Ask a completely different question that will {angle}.{avoid_clause} "
                'Output ONLY {"question": "One complete interview question?"}.'
            )

    return None, last_error or "AI failed"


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

    prompt = (
        f"Generate ONE practical technical interview question for a {level} {role} candidate.\n"
        'Return ONLY compact valid JSON: {"question": "One complete interview question?"}\n'
        "Requirements: single question ending with ?, concise (max 25 words), no numbering, "
        "no rules, no weak areas, no evaluation scores, and no extra text."
    )

    question, err_msg = _generate_clean_interview_question(
        prompt,
        timeout=get_task_timeout("interview_start"),
        max_attempts=2,
    )

    if err_msg and err_msg.startswith("AI Error"):
        return {
            "success": False,
            "message": err_msg
        }

    if not question:
        return {
            "success": False,
            "message": "AI failed"
        }

    interview = create_interview_session(

        data.user_email,

        role,

        level,

        question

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

        "question": question

    }


# ======================================================
# NEXT QUESTION
# ======================================================

def generate_question(

    role,

    level,

    previous_questions,

    last_answer=None,

):

    clean_previous = [
        _sanitize_history_question(q)
        for q in (previous_questions or [])
        if _sanitize_history_question(q)
    ]
    asked_norm_set = {
        normalize_question_text(q)
        for q in clean_previous
        if normalize_question_text(q)
    }

    previous_block = "\n".join(f"- {q}" for q in clean_previous) if clean_previous else "None"
    answer_context = ""
    if isinstance(last_answer, str) and last_answer.strip():
        trimmed_answer = " ".join(last_answer.strip().split())[:300]
        answer_context = (
            f"\nCandidate's Last Answer:\n{trimmed_answer}\n"
            "Ask either a genuinely deeper follow-up on a specific point in that answer "
            "or a distinct relevant concept not yet covered.\n"
        )

    prompt = (
        f"Generate ONE new practical technical interview question for a {level} {role} candidate.\n"
        f"Previously Asked Questions (DO NOT REPEAT OR PARAPHRASE):\n{previous_block}\n"
        f"{answer_context}"
        'Return ONLY compact valid JSON: {"question": "One complete interview question?"}\n'
        "Requirements: single new question ending with ?, concise (max 25 words), "
        "never repeat previous questions, no numbering, no rules, no weak areas, and no evaluation."
    )

    question, _err_msg = _generate_clean_interview_question(
        prompt,
        timeout=get_task_timeout("interview_next"),
        existing_questions=asked_norm_set,
        max_attempts=3,
        asked_list=clean_previous,
    )

    return question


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

    prior_items = [
        f"Q{i+1}: {_sanitize_history_question(q['question'])}\nA{i+1}: {str(q.get('answer', '')).strip()}"
        for i, q in enumerate(interview["questions"][:current_index])
    ]
    prior_history_block = (
        "Prior Interview Context (background only, do NOT score these):\n"
        + "\n\n".join(prior_items)
        + "\n\n"
        if prior_items
        else ""
    )

    current_q = _sanitize_history_question(interview["questions"][current_index]["question"])
    current_a = str(interview["questions"][current_index].get("answer", "")).strip()

    prompt = f"""
You are a senior technical interviewer.

Candidate Role:
{role}

Difficulty:
{level}

{prior_history_block}CURRENT Question and Candidate Answer (EVALUATE ONLY THIS):
Q{current_index + 1}: {current_q}
A{current_index + 1}: {current_a}

Strict Evaluation Rules:
- Evaluate ONLY the CURRENT answer (A{current_index + 1}).
- Base all scores, feedback, and strengths STRICTLY on concepts the candidate explicitly stated in A{current_index + 1}.
- Do NOT reward or assume concepts the candidate never mentioned in A{current_index + 1}.
- If A{current_index + 1} is incomplete, vague, or incorrect, score proportionally lower and list missing concepts under weaknesses.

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

    ai, error_msg, is_json_error, raw_evaluation = generate_validated_json(
        ask_gemini,
        prompt,
        validator=validate_interview_eval,
        temperature=0,
        max_tokens=400,
        num_ctx=4096,
        response_format=INTERVIEW_EVAL_SCHEMA,
        timeout=get_task_timeout("interview_eval"),
    )

    if raw_evaluation and not raw_evaluation.startswith("AI Error"):
        print("\n========== AI RAW ==========")
        print(raw_evaluation)
        print("============================\n")

    if error_msg:
        if error_msg.startswith("AI Error"):
            return {
                "success": False,
                "message": error_msg
            }
        if is_json_error:
            return {
                "success": False,
                "message": "AI returned invalid JSON."
            }
        return {
            "success": False,
            "message": f"AI evaluation failed validation: {error_msg}"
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

        previous_questions,

        last_answer=data.answer,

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
