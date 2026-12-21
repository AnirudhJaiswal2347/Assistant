"""Configuration loading and validation for JARVIS."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

from prompts import JARVIS_SYSTEM_PROMPT

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_TEMPERATURE = 0.7
DEFAULT_VOICE = "en-GB-RyanNeural"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
_PLACEHOLDER_KEYS = {"your_gemini_api_key_here", "your-api-key-here", ""}


@dataclass(frozen=True, slots=True)
class Settings:
    """Runtime settings for the assistant session."""

    api_key: str
    model: str = DEFAULT_MODEL
    temperature: float = DEFAULT_TEMPERATURE
    system_instruction: str = JARVIS_SYSTEM_PROMPT
    voice: str = DEFAULT_VOICE
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT


def load_settings() -> Settings:
    """Load configuration from `.env` and environment variables.

    Raises:
        ValueError: If `GEMINI_API_KEY` is missing/placeholder or a numeric
            setting cannot be parsed cleanly.
    """
    load_dotenv()

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key.lower() in _PLACEHOLDER_KEYS:
        raise ValueError(
            "GEMINI_API_KEY is not set. Copy `.env.example` to `.env` and add "
            "a valid Gemini API key."
        )

    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL

    raw_temperature = os.getenv("GEMINI_TEMPERATURE", "").strip()
    if raw_temperature:
        try:
            temperature = float(raw_temperature)
        except ValueError as exc:
            raise ValueError(
                f"GEMINI_TEMPERATURE must be a number, got {raw_temperature!r}."
            ) from exc
        if not 0.0 <= temperature <= 2.0:
            raise ValueError(
                f"GEMINI_TEMPERATURE must be between 0.0 and 2.0, got {temperature}."
            )
    else:
        temperature = DEFAULT_TEMPERATURE

    voice = os.getenv("JARVIS_VOICE", DEFAULT_VOICE).strip() or DEFAULT_VOICE
    host = os.getenv("JARVIS_HOST", DEFAULT_HOST).strip() or DEFAULT_HOST

    raw_port = os.getenv("JARVIS_PORT", "").strip()
    if raw_port:
        try:
            port = int(raw_port)
        except ValueError as exc:
            raise ValueError(f"JARVIS_PORT must be an integer, got {raw_port!r}.") from exc
        if not 1 <= port <= 65535:
            raise ValueError(f"JARVIS_PORT must be between 1 and 65535, got {port}.")
    else:
        port = DEFAULT_PORT

    return Settings(
        api_key=api_key,
        model=model,
        temperature=temperature,
        system_instruction=JARVIS_SYSTEM_PROMPT,
        voice=voice,
        host=host,
        port=port,
    )
