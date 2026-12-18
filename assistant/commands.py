"""Extensible slash-command registry for the JARVIS CLI."""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass

from assistant.engine import JarvisEngine
from prompts import CLEAR_CONFIRMATIONS, SIGN_OFFS


@dataclass(frozen=True, slots=True)
class CommandResult:
    """Outcome of running a built-in slash command."""

    message: str | None = None
    should_exit: bool = False


CommandHandler = Callable[[JarvisEngine, str], CommandResult]


@dataclass(frozen=True, slots=True)
class CommandSpec:
    """Metadata and handler for a registered slash command."""

    name: str
    description: str
    handler: CommandHandler


class CommandRegistry:
    """Maps slash commands (e.g., `/clear`, `/exit`) to handlers."""

    def __init__(self) -> None:
        self._commands: dict[str, CommandSpec] = {}

    def register(
        self,
        name: str,
        handler: CommandHandler,
        *,
        description: str = "",
    ) -> None:
        """Register a command by its leading-slash name (case-insensitive)."""
        normalized = name.strip().lower()
        if not normalized.startswith("/"):
            raise ValueError(f"Command name must start with '/', got {name!r}.")
        self._commands[normalized] = CommandSpec(
            name=normalized,
            description=description,
            handler=handler,
        )

    @property
    def names(self) -> tuple[str, ...]:
        """Return registered command names in insertion order."""
        return tuple(self._commands.keys())

    def dispatch(self, raw_input: str, engine: JarvisEngine) -> CommandResult | None:
        """Execute a slash command if `raw_input` matches one.

        Returns `None` when input is not a slash command so the caller can
        forward it to the conversation engine.
        """
        stripped = raw_input.strip()
        if not stripped.startswith("/"):
            return None

        parts = stripped.split(maxsplit=1)
        cmd_name = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""

        spec = self._commands.get(cmd_name)
        if spec is None:
            available = ", ".join(self.names)
            return CommandResult(
                message=(
                    f"Unrecognised command `{cmd_name}`. "
                    f"Available commands: {available}."
                )
            )

        return spec.handler(engine, args)


def _handle_clear(engine: JarvisEngine, _args: str) -> CommandResult:
    engine.reset()
    return CommandResult(message=random.choice(CLEAR_CONFIRMATIONS))


def _handle_exit(_engine: JarvisEngine, _args: str) -> CommandResult:
    return CommandResult(message=random.choice(SIGN_OFFS), should_exit=True)


def build_default_registry() -> CommandRegistry:
    """Create the default command registry with v0.1 built-in commands."""
    registry = CommandRegistry()
    registry.register("/clear", _handle_clear, description="Reset session memory")
    registry.register("/exit", _handle_exit, description="Exit JARVIS")
    return registry
