"""Gemini LLM access."""

from google import genai

from ..config import settings


def llm_available() -> bool:
    return bool(settings.gemini_api_key)


def complete(system: str, user: str, max_tokens: int = 1000) -> str:
    client = genai.Client(api_key=settings.gemini_api_key)

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=f"{system}\n\n{user}",
        config={
            "max_output_tokens": max_tokens,
        },
    )

    return (response.text or "").strip()