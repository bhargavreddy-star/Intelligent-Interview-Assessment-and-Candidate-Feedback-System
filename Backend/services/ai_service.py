from typing import Any

from services.ollama_service import PRIORITY_INTERACTIVE, generate_chat_response


def ask_gemini(
    prompt,
    *,
    temperature: float = 0.4,
    max_tokens: int = 5000,
    num_ctx: int | None = None,
    top_p: float | None = None,
    response_format: str | dict[str, Any] | None = None,
    timeout: float | None = None,
    metadata_out: dict[str, Any] | None = None,
    priority: int = PRIORITY_INTERACTIVE,
):
    """Generate a completion using the local Ollama chat provider."""
    if not isinstance(prompt, str) or not prompt.strip():
        return "AI Error: Empty prompt"

    answer = generate_chat_response(
        prompt,
        temperature=temperature,
        max_tokens=max_tokens,
        num_ctx=num_ctx,
        top_p=top_p,
        response_format=response_format,
        timeout=timeout,
        metadata_out=metadata_out,
        priority=priority,
    )

    if answer.startswith("AI Error"):
        print(f"Ollama Error: {answer}")
        return answer

    print("AI RESPONSE LENGTH =", len(answer))
    return answer
