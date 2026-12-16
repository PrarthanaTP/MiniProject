
"""Gemini LLM access with retry handling."""

import logging
import time

from google import genai

from ..config import settings

log = logging.getLogger(__name__)


def llm_available() -> bool:
    return bool(settings.gemini_api_key)


def complete(system: str, user: str, max_tokens: int = 1000) -> str:
    client = genai.Client(api_key=settings.gemini_api_key)

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=f"{system}\n\n{user}",
                config={"max_output_tokens": max_tokens},
            )
            return (response.text or "").strip()

        except Exception as exc:
            if attempt == 2:
                raise

            log.warning(
                "Gemini request failed (attempt %s/3): %s",
                attempt + 1,
                exc,
            )
            time.sleep(2 ** attempt)
