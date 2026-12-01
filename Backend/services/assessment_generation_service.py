import json

from services.ai_service import (
    ask_gemini
)


def generate_assessment_questions(data):

    role = data.role.strip()
    description = data.description.strip()

    if not role:
        return {
            "success": False,
            "message": "Role is required"
        }

    prompt = f"""
You are a senior technical interviewer.

Generate exactly 10 multiple-choice assessment questions.

Role:
{role}

Role Description:
{description}

IMPORTANT:

Questions must be tailored specifically to the role and description.

Distribution:

- 4 Technical Questions
- 3 Aptitude Questions
- 3 Communication Questions

Technical Questions Rules:

- Focus on technologies mentioned in the role description.
- Ask real interview-level questions.
- Avoid generic programming questions.

- For Frontend Developer focus on:
React,
JavaScript,
HTML,
CSS,
DOM,
APIs,
State Management,
Accessibility,
Performance Optimization.

- For Backend Developer focus on:
APIs,
Databases,
Authentication,
Node.js,
Express,
Scalability.

- For Data Analyst focus on:
SQL,
Excel,
Python,
Statistics,
Data Visualization.

- For Data Scientist focus on:
Machine Learning,
Pandas,
NumPy,
Feature Engineering,
Statistics.

- For AI Engineer focus on:
LLMs,
Transformers,
Prompt Engineering,
RAG,
Embeddings,
Vector Databases,
Deep Learning.

Aptitude Questions Rules:

- Moderate difficulty.
- Logical reasoning.
- Quantitative aptitude.
- Analytical thinking.

Communication Questions Rules:

- Workplace communication.
- Team collaboration.
- Client interaction.
- Conflict resolution.
- Leadership situations.

Return ONLY valid JSON.

Format:

[
  {{
    "question":"Question text",
    "options":[
      "Option A",
      "Option B",
      "Option C",
      "Option D"
    ],
    "answer":"Option A",
    "category":"Technical"
  }}
]

Rules:

- Exactly 10 questions.
- Exactly 4 options per question.
- Answer must exactly match one option.
- Categories must be only:
  Technical
  Aptitude
  Communication

No markdown.
No explanations.
No extra text.
Return only JSON.
"""

    response = ask_gemini(prompt)

    if not response:
        return {
            "success": False,
            "message": "AI did not return a response"
        }

    if response.startswith("AI Error"):
        return {
            "success": False,
            "message": response
        }

    try:

        questions = json.loads(response)

        for q in questions:

            if (
                "options" in q
                and "answer" in q
                and q["answer"] not in q["options"]
            ):
                q["answer"] = q["options"][0]

        return {
            "success": True,
            "questions": questions
        }

    except Exception:

        return {
            "success": False,
            "message": "Failed to parse AI response",
            "raw_response": response
        }