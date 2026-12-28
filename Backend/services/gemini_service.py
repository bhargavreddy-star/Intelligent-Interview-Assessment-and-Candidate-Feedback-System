from services.ollama_service import generate_chat_response


def ask_gemini(prompt: str):
    """Generate a short completion via the shared local Ollama provider."""
    return generate_chat_response(
        prompt,
        temperature=0.7,
        max_tokens=1000,
        num_ctx=4096,
    )
