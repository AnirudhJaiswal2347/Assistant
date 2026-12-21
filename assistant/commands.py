"""Extensible slash-command registry for the JARVIS CLI."""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass

from assistant.engine import JarvisEngine
from assistant.tools import get_system_stats
from assistant.voice import VoiceError, VoiceSynthesizer, listen_once
from prompts import CLEAR_CONFIRMATIONS, SIGN_OFFS


@dataclass(frozen=True, slots=True)
class CommandContext:
    """Shared runtime dependencies passed to slash-command handlers."""

    engine: JarvisEngine
    voice: VoiceSynthesizer | None = None


@dataclass(frozen=True, slots=True)
class CommandResult:
    """Outcome of running a built-in slash command."""

    message: str | None = None
    should_exit: bool = False
    speak: bool = True
    submit_message: str | None = None


CommandHandler = Callable[[CommandContext, str], CommandResult]


@dataclass(frozen=True, slots=True)
class CommandSpec:
    """Metadata and handler for a registered slash command."""

    name: str
    description: str
    handler: CommandHandler


class CommandRegistry:
    """Maps slash commands (e.g., `/clear`, `/exit`, `/mute`) to handlers."""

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

    def dispatch(
        self,
        raw_input: str,
        engine: JarvisEngine,
        *,
        voice: VoiceSynthesizer | None = None,
    ) -> CommandResult | None:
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
                ),
                speak=False,
            )

        return spec.handler(CommandContext(engine=engine, voice=voice), args)


def _handle_clear(ctx: CommandContext, _args: str) -> CommandResult:
    ctx.engine.reset()
    return CommandResult(message=random.choice(CLEAR_CONFIRMATIONS))


def _handle_exit(_ctx: CommandContext, _args: str) -> CommandResult:
    return CommandResult(message=random.choice(SIGN_OFFS), should_exit=True)


def _handle_mute(ctx: CommandContext, _args: str) -> CommandResult:
    if ctx.voice is None:
        return CommandResult(message="Voice output is already disabled.", speak=False)
    ctx.voice.set_muted(True)
    return CommandResult(message="Voice output muted. Silence restored.", speak=False)


def _handle_unmute(ctx: CommandContext, _args: str) -> CommandResult:
    if ctx.voice is None:
        return CommandResult(
            message="Voice subsystem is not attached in this session.",
            speak=False,
        )
    ctx.voice.set_muted(False)
    return CommandResult(
        message="Voice output restored. Try to savor the restraint.",
        speak=True,
    )


def _handle_voice(ctx: CommandContext, args: str) -> CommandResult:
    if ctx.voice is None:
        return CommandResult(
            message="Voice subsystem is not attached in this session.",
            speak=False,
        )
    action = args.strip().lower()
    if action in {"on", "unmute"}:
        ctx.voice.set_muted(False)
    elif action in {"off", "mute"}:
        ctx.voice.set_muted(True)
    elif action == "":
        ctx.voice.toggle_mute()
    else:
        return CommandResult(
            message="Usage: /voice [on|off]",
            speak=False,
        )

    state = "muted" if ctx.voice.muted else f"active ({ctx.voice.voice_name})"
    return CommandResult(
        message=f"Voice output is now {state}.",
        speak=not ctx.voice.muted,
    )


def _handle_stats(_ctx: CommandContext, _args: str) -> CommandResult:
    stats = get_system_stats()
    parts = [
        f"CPU {stats['cpu_percent']}%",
        f"RAM {stats['ram_percent']}% ({stats['ram_used_gb']}/{stats['ram_total_gb']} GB)",
    ]
    if stats["battery"] is not None:
        charging = "charging" if stats["battery"]["plugged_in"] else "on battery"
        parts.append(f"Battery {stats['battery']['percent']}% ({charging})")
    parts.append(stats["current_time"])
    return CommandResult(message=" | ".join(parts), speak=False)


def _handle_listen(_ctx: CommandContext, _args: str) -> CommandResult:
    print("\nJARVIS: Listening…")
    try:
        transcript = listen_once()
    except VoiceError as exc:
        return CommandResult(message=str(exc), speak=False)

    if not transcript:
        return CommandResult(message="I didn't catch anything intelligible.", speak=False)

    print(f"You (voice): {transcript}")
    return CommandResult(submit_message=transcript, speak=False)


def build_default_registry() -> CommandRegistry:
    """Create the default command registry with v0.2 built-in commands."""
    registry = CommandRegistry()
    registry.register("/clear", _handle_clear, description="Reset session memory")
    registry.register("/stats", _handle_stats, description="Show system telemetry")
    registry.register("/mute", _handle_mute, description="Mute speech output")
    registry.register("/unmute", _handle_unmute, description="Unmute speech output")
    registry.register("/voice", _handle_voice, description="Toggle speech output")
    registry.register("/listen", _handle_listen, description="Optional CLI mic input")
    registry.register("/exit", _handle_exit, description="Exit JARVIS")
    return registry
