"""Gemini conversation engine for JARVIS."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import errors, types

from assistant.config import Settings


class JarvisError(RuntimeError):
    """Raised when the assistant backend fails to process a request."""


@dataclass(frozen=True, slots=True)
class ToolCallRecord:
    """Summary of a function-calling tool invoked during a turn."""

    name: str
    args: dict[str, Any]
    result: Any = None


@dataclass(frozen=True, slots=True)
class EngineReply:
    """Assistant reply text along with metadata for tools called during the turn."""

    text: str
    tool_calls: tuple[ToolCallRecord, ...] = ()


def _extract_tool_calls(new_history: Sequence[Any]) -> tuple[ToolCallRecord, ...]:
    """Pull function call/response pairs from newly appended chat history items."""
    calls: list[ToolCallRecord] = []
    responses: dict[str, Any] = {}

    for content in new_history:
        parts = getattr(content, "parts", None) or []
        for part in parts:
            fc = getattr(part, "function_call", None)
            if fc is not None:
                name = getattr(fc, "name", "") or "unknown_tool"
                raw_args = getattr(fc, "args", None)
                args = dict(raw_args) if isinstance(raw_args, dict) else {}
                calls.append(ToolCallRecord(name=name, args=args))
            fr = getattr(part, "function_response", None)
            if fr is not None:
                name = getattr(fr, "name", "") or "unknown_tool"
                responses[name] = getattr(fr, "response", None)

    if not calls:
        return ()

    return tuple(
        ToolCallRecord(name=call.name, args=call.args, result=responses.get(call.name))
        for call in calls
    )


class JarvisEngine:
    """Manages a stateful Gemini chat session with optional function-calling tools.

    Decoupled from CLI/Web I/O so both `main.py` and `server.py` share the exact
    same persona, conversation memory, and tool-calling pipeline.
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
    def tool_names(self) -> tuple[str, ...]:
        """Return the names of registered function-calling tools."""
        if not self._tools:
            return ()
        return tuple(getattr(tool, "__name__", str(tool)) for tool in self._tools)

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

    def send_with_meta(self, message: str) -> EngineReply:
        """Send a user message and return both reply text and any tools executed."""
        before_len = self.message_count
        try:
            response = self._chat.send_message(message)
        except errors.APIError as exc:
            raise JarvisError(f"Gemini API error: {exc.message or exc}") from exc
        except Exception as exc:
            raise JarvisError(f"Unexpected assistant error: {exc}") from exc

        new_history = self._chat.get_history()[before_len:]
        tool_calls = _extract_tool_calls(new_history)

        text = (response.text or "").strip()
        if not text:
            text = "I received an empty response. Even my better half is speechless."

        return EngineReply(text=text, tool_calls=tool_calls)

    def send(self, message: str) -> str:
        """Send a user message and return only the assistant's reply text."""
        return self.send_with_meta(message).text

    def reset(self) -> None:
        """Clear conversation history by starting a fresh chat session."""
        self._chat = self._create_chat()
