"""
Thin async client for the Google Gemini REST API.

The API key is read from the server environment (aq-backend/.env) and sent in
the `x-goog-api-key` header — it never appears in URLs, logs, or responses,
and the browser never sees it.
"""

from __future__ import annotations

import json
import re

import httpx

from app.config import settings
from app.utils.logging import get_logger

logger = get_logger(__name__)

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
# Tried in order; the first one the key can use wins and is remembered.
FALLBACK_MODELS = ["gemini-flash-latest", "gemini-2.5-flash", "gemini-2.0-flash"]


class GeminiError(RuntimeError):
    """Raised with a message that is safe to show to the user."""


_client: httpx.AsyncClient | None = None
_working_model: str | None = None


def is_configured() -> bool:
    return bool(settings.GEMINI_API_KEY) and settings.GEMINI_API_KEY != "your-gemini-api-key-here"


def active_model() -> str:
    return _working_model or settings.GEMINI_MODEL


def _http() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=settings.GEMINI_TIMEOUT_S)
    return _client


def _candidate_models() -> list[str]:
    seen, out = set(), []
    for m in [_working_model, settings.GEMINI_MODEL, *FALLBACK_MODELS]:
        if m and m not in seen:
            seen.add(m)
            out.append(m)
    return out


async def generate(prompt: str, *, system: str | None = None, json_mode: bool = False,
                   temperature: float = 0.4) -> str:
    """Send one prompt to Gemini and return the text of the reply."""
    global _working_model
    if not is_configured():
        raise GeminiError("GEMINI_API_KEY is not set in aq-backend/.env")

    body: dict = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature},
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"

    headers = {"x-goog-api-key": settings.GEMINI_API_KEY, "Content-Type": "application/json"}
    last_error = "unknown error"

    for model in _candidate_models():
        try:
            res = await _http().post(f"{BASE_URL}/{model}:generateContent", headers=headers, json=body)
        except httpx.TimeoutException:
            raise GeminiError("Gemini took too long to respond — try again.")
        except httpx.HTTPError as e:
            raise GeminiError(f"Could not reach Gemini ({type(e).__name__}).")

        if res.status_code == 404:          # model name not available to this key
            last_error = f"model '{model}' not found"
            logger.warning(f"Gemini {last_error}; trying next model")
            continue
        if res.status_code in (401, 403):
            raise GeminiError("Gemini rejected the API key — check GEMINI_API_KEY in aq-backend/.env.")
        if res.status_code == 400 and "API key" in res.text:
            raise GeminiError("Gemini API key is invalid — check GEMINI_API_KEY in aq-backend/.env.")
        if res.status_code == 429:
            raise GeminiError("Gemini rate limit / quota reached — wait a minute and retry.")
        if res.status_code >= 400:
            logger.error(f"Gemini HTTP {res.status_code}: {res.text[:300]}")
            raise GeminiError(f"Gemini returned an error (HTTP {res.status_code}).")

        data = res.json()
        candidates = data.get("candidates") or []
        if not candidates:
            reason = (data.get("promptFeedback") or {}).get("blockReason", "no candidates")
            raise GeminiError(f"Gemini returned no answer ({reason}).")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        if not text.strip():
            raise GeminiError("Gemini returned an empty answer.")

        if _working_model != model:
            _working_model = model
            logger.info(f"Using Gemini model: {model}")
        return text

    raise GeminiError(f"No usable Gemini model ({last_error}). Set GEMINI_MODEL in aq-backend/.env.")


def parse_json(text: str) -> dict:
    """Parse a JSON object from a model reply, tolerating ``` fences / chatter."""
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.S)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start:end + 1])
        raise GeminiError("Gemini's answer was not valid JSON.")
