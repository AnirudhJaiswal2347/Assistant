"""CLI entrypoint for JARVIS v0.2."""

from __future__ import annotations

import argparse
import random
import sys

from assistant import (
    CommandRegistry,
    JarvisEngine,
    JarvisError,
    VoiceSynthesizer,
    build_default_registry,
    get_default_tools,
    load_settings,
)
from prompts import BOOT_GREETING, SIGN_OFFS


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse optional CLI flags."""
    parser = argparse.ArgumentParser(description="JARVIS v0.2 terminal assistant")
    parser.add_argument(
        "--voice",
        action="store_true",
        help="Enable spoken replies on startup (toggle anytime with /mute or /unmute).",
    )
    return parser.parse_args(argv)


def print_banner(
    engine: JarvisEngine,
    commands: CommandRegistry,
    voice: VoiceSynthesizer,
) -> None:
    """Display a minimal startup banner."""
    command_list = ", ".join(commands.names)
    tools_list = ", ".join(engine.tool_names) or "none"
    voice_state = "muted" if voice.muted else f"on ({voice.voice_name})"
    print("=" * 64)
    print("JARVIS v0.2")
    print(f"Model: {engine.model} | Voice: {voice_state}")
    print(f"Tools: {tools_list}")
    print(f"Commands: {command_list}")
    print("=" * 64)
    print(f"\nJARVIS: {BOOT_GREETING}")


def run_cli(
    engine: JarvisEngine,
    commands: CommandRegistry,
    voice: VoiceSynthesizer,
) -> int:
    """Run the interactive terminal chat loop."""
    print_banner(engine, commands, voice)
    voice.speak_cli(BOOT_GREETING)

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (KeyboardInterrupt, EOFError):
            sign_off = random.choice(SIGN_OFFS)
            print(f"\n\nJARVIS: {sign_off}")
            voice.speak_cli(sign_off)
            return 0

        if not user_input:
            continue

        command_result = commands.dispatch(user_input, engine, voice=voice)
        if command_result is not None:
            if command_result.message:
                print(f"\nJARVIS: {command_result.message}")
                if command_result.speak:
                    voice.speak_cli(command_result.message)
            if command_result.should_exit:
                return 0
            if command_result.submit_message:
                user_input = command_result.submit_message
            else:
                continue

        try:
            reply = engine.send_with_meta(user_input)
        except JarvisError as exc:
            print(f"\nJARVIS: I encountered a complication — {exc}")
            continue

        if reply.tool_calls:
            used = ", ".join(call.name for call in reply.tool_calls)
            print(f"\n[tool: {used}]")

        print(f"\nJARVIS: {reply.text}")
        voice.speak_cli(reply.text)


def main(argv: list[str] | None = None) -> int:
    """Bootstrap configuration, tools, voice, engine, and CLI loop."""
    args = parse_args(argv)
    try:
        settings = load_settings()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    engine = JarvisEngine(settings, tools=get_default_tools())
    voice = VoiceSynthesizer(voice_name=settings.voice, muted=not args.voice)
    commands = build_default_registry()
    return run_cli(engine, commands, voice)


if __name__ == "__main__":
    sys.exit(main())
