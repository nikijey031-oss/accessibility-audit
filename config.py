import logging
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types


class GeminiError(Exception):
    """Safe diagnostic for the frontend."""


def request_text(client, model, prompt, options):
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=model, contents=prompt, config=options
            )
            return response.text
        except Exception as exc:
            code = getattr(exc, "code", None)
            if code in (500, 502, 503, 504):
                if attempt < 2:
                    time.sleep(2 ** (attempt + 1))
                    continue
                raise GeminiError(
                    f"Gemini is temporarily unavailable (HTTP {code}) after 3 attempts. "
                    "Try again in a few minutes."
                ) from None
            if code == 429:
                raise GeminiError("Gemini rate or quota limit reached (429). Check quota before retrying.") from None
            if code in (401, 403):
                raise GeminiError("Gemini denied access. Check your API key and project permissions.") from None
            if code == 404:
                raise GeminiError("Gemini model unavailable. Check GEMINI_MODEL and model access.") from None
            raise


def generate(prompt: str, schema: dict | None = None) -> str:
    load_dotenv(Path(__file__).with_name(".env"))
    key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "").strip()
    if not key or not model:
        raise GeminiError("Set GEMINI_API_KEY and GEMINI_MODEL in the environment or .env.")

    options = None
    if schema:
        options = types.GenerateContentConfig(
            response_mime_type="application/json", response_json_schema=schema
        )
    try:
        with genai.Client(api_key=key) as client:
            text = request_text(client, model, prompt, options)
    except GeminiError:
        raise
    except Exception as exc:
        logging.warning("Gemini call failed (%s)", type(exc).__name__)
        # Provider exceptions can contain sensitive request details.
        raise GeminiError("Gemini request failed. Check connectivity, model access and quota.") from None
    if not text or not text.strip():
        raise GeminiError("Gemini returned an empty response.")
    return text.strip()
