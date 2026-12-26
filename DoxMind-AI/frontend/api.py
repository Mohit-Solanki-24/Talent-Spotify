"""HTTP client for the DoxMind AI backend. The UI talks to the backend only through here."""
import os

import requests

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")


class APIError(Exception):
    """A message that is safe to show to the user."""


def _request(method: str, path: str, timeout: int = 10, **kwargs) -> dict:
    try:
        response = requests.request(method, API_URL + path, timeout=timeout, **kwargs)
    except requests.Timeout as exc:
        raise APIError("The server took too long to reply. Please retry.") from exc
    except requests.RequestException as exc:
        raise APIError(f"Cannot reach the backend at {API_URL}. Is FastAPI running?") from exc
    try:
        data = response.json()
    except ValueError:
        data = None
    if response.ok and isinstance(data, dict):
        return data
    detail = data.get("detail") if isinstance(data, dict) else None
    if isinstance(detail, list):  # FastAPI validation errors
        detail = "; ".join(str(item.get("msg", item)) for item in detail)
    raise APIError(detail or f"Server error ({response.status_code}).")


def health() -> dict:
    return _request("GET", "/health", timeout=3)


def remove_document(filename: str) -> None:
    _request("DELETE", "/documents", params={"filename": filename})


def documents() -> list[dict]:
    return _request("GET", "/documents")["documents"]


def upload(files) -> list[dict]:
    payload = [("files", (f.name, f.getvalue())) for f in files]
    return _request("POST", "/documents", timeout=300, files=payload)["results"]


def chat(question: str, history: list[dict]) -> dict:
    turns = [{"role": m["role"], "content": m["content"]} for m in history]
    # A follow-up makes two LLM calls, each with retries.
    return _request("POST", "/chat", timeout=200, json={"question": question, "history": turns})
