"""Gemini conversation engine for JARVIS."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from google import genai
from google.genai import errors, types

from assistant.config import Settings


class JarvisError(RuntimeError):
    """Raised when the assistant backend fails to process a request."""


class JarvisEngine:
    """Manages a stateful Gemini chat session.

    Decoupled from CLI I/O so future frontends (voice, GUI, messaging) and
    capabilities (web search, system tools via `tools`) can plug in cleanly.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        tools: Sequence[Any] | None = None,
    ) -> None:
        self._settings = settings
        self._tools = list(tools) if tools else None
        self._client = genai.Client(api_key=settings.api_key)
        self._chat = self._create_chat()

    @property
    def model(self) -> str:
        """Return the active Gemini model name."""
        return self._settings.model

    @property
    def message_count(self) -> int:
        """Return the number of turns currently stored in session history."""
        return len(self._chat.get_history())

    def _build_config(self) -> types.GenerateContentConfig:
        config_kwargs: dict[str, Any] = {
            "system_instruction": self._settings.system_instruction,
            "temperature": self._settings.temperature,
        }
        if self._tools:
            config_kwargs["tools"] = self._tools
        return types.GenerateContentConfig(**config_kwargs)

    def _create_chat(self) -> Any:
        return self._client.chats.create(
            model=self._settings.model,
            config=self._build_config(),
        )

    def send(self, message: str) -> str:
        """Send a user message and return the assistant's reply text."""
        try:
            response = self._chat.send_message(message)
        except errors.APIError as exc:
            raise JarvisError(f"Gemini API error: {exc.message or exc}") from exc
        except Exception as exc:
            raise JarvisError(f"Unexpected assistant error: {exc}") from exc

        text = (response.text or "").strip()
        if not text:
            return "I received an empty response. Even my better half is speechless."
        return text

    def reset(self) -> None:
        """Clear conversation history by starting a fresh chat session."""
        self._chat = self._create_chat()
