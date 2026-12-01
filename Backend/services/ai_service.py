import os

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

GROQ_API_KEY = os.getenv(
    "GROQ_API_KEY"
)

if not GROQ_API_KEY:
    raise ValueError(
        "GROQ_API_KEY not found in .env"
    )

client = Groq(
    api_key=GROQ_API_KEY
)


def ask_gemini(prompt):

    if not prompt.strip():

        return (
            "AI Error: Empty prompt"
        )

    try:

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.4,
            max_tokens=5000
        )

        answer = (
            response
            .choices[0]
            .message
            .content
        )

        print("AI RESPONSE LENGTH =", len(answer))

        if not answer:

            return (
                "AI Error: Empty response"
            )

        return answer

    except Exception as e:

        print(
            f"Groq Error: {str(e)}"
        )

        return (
            f"AI Error: {str(e)}"
        )