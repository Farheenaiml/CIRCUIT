"""Shared server-side Groq Chat Completions client."""

import httpx

from app.core.config import settings


class GroqError(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message
        super().__init__(message)


async def complete(messages: list[dict[str, str]], max_tokens: int = 1200) -> str:
    if not settings.groq_api_key:
        raise GroqError(503, "Groq is not configured. Set GROQ_API_KEY in backend/.env and restart the API.")

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                json={
                    "model": settings.groq_model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": 0.2,
                },
            )
    except httpx.TimeoutException as exc:
        raise GroqError(504, "Groq did not respond before the request timed out.") from exc
    except httpx.HTTPError as exc:
        raise GroqError(502, "Could not reach Groq. Check the backend network connection and retry.") from exc

    if response.is_error:
        if response.status_code == 429:
            raise GroqError(429, "Groq rate limit reached. Please retry shortly.")
        if response.status_code in (401, 403):
            raise GroqError(502, "Groq rejected the configured API key. Check GROQ_API_KEY.")
        if response.status_code == 404:
            raise GroqError(502, "Groq could not find the configured model. Check GROQ_MODEL and confirm model access.")
        raise GroqError(502, f"Groq returned HTTP {response.status_code}.")

    try:
        content = response.json()["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise GroqError(502, "Groq returned an invalid chat response.") from exc
    if not isinstance(content, str) or not content.strip():
        raise GroqError(502, "Groq returned an empty chat response.")
    return content.strip()
