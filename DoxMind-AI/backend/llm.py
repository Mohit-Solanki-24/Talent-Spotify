"""Thin Groq wrapper that turns API failures into readable errors."""
import groq

from . import config


class LLMError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def check_configured() -> None:
    if not config.GROQ_API_KEY:
        raise LLMError("GROQ_API_KEY is missing. Add it to the .env file and restart the server.", 503)


def complete(system: str, user: str, json_mode: bool = False) -> str:
    check_configured()
    options = {}
    if json_mode:
        options["response_format"] = {"type": "json_object"}
    if "gpt-oss" in config.GROQ_MODEL:
        options["reasoning_effort"] = "low"
    try:
        client = groq.Groq(api_key=config.GROQ_API_KEY, timeout=30, max_retries=2)
        response = client.chat.completions.create(
            model=config.GROQ_MODEL, temperature=0, max_completion_tokens=1500,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            **options,
        )
    except groq.AuthenticationError as exc:
        raise LLMError("Groq rejected the API key. Check GROQ_API_KEY.") from exc
    except groq.RateLimitError as exc:
        raise LLMError("Groq free-tier rate limit reached. Wait a minute and retry.", 429) from exc
    except groq.NotFoundError as exc:
        raise LLMError(f"Model '{config.GROQ_MODEL}' is not available. Change GROQ_MODEL.") from exc
    except groq.APIConnectionError as exc:
        raise LLMError("Could not reach Groq. Check your internet connection.") from exc
    except groq.APIError as exc:
        raise LLMError(f"Groq request failed: {exc.message}") from exc
    content = response.choices[0].message.content
    if not content:
        raise LLMError("The LLM returned an empty response. Please retry.")
    return content.strip()
