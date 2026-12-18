"""CLI entrypoint for JARVIS v0.1."""

from __future__ import annotations

import random
import sys

from assistant import (
    CommandRegistry,
    JarvisEngine,
    JarvisError,
    build_default_registry,
    load_settings,
)
from prompts import BOOT_GREETING, SIGN_OFFS


def print_banner(model: str, commands: CommandRegistry) -> None:
    """Display a minimal startup banner."""
    command_list = ", ".join(commands.names)
    print("=" * 56)
    print("JARVIS v0.1")
    print(f"Model: {model} | Commands: {command_list}")
    print("=" * 56)
    print(f"\nJARVIS: {BOOT_GREETING}")


def run_cli(engine: JarvisEngine, commands: CommandRegistry) -> int:
    """Run the interactive terminal chat loop."""
    print_banner(engine.model, commands)

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (KeyboardInterrupt, EOFError):
            print(f"\n\nJARVIS: {random.choice(SIGN_OFFS)}")
            return 0

        if not user_input:
            continue

        command_result = commands.dispatch(user_input, engine)
        if command_result is not None:
            if command_result.message:
                print(f"\nJARVIS: {command_result.message}")
            if command_result.should_exit:
                return 0
            continue

        try:
            reply = engine.send(user_input)
        except JarvisError as exc:
            print(f"\nJARVIS: I encountered a complication — {exc}")
            continue

        print(f"\nJARVIS: {reply}")


def main() -> int:
    """Bootstrap configuration, engine, and CLI loop."""
    try:
        settings = load_settings()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    engine = JarvisEngine(settings)
    commands = build_default_registry()
    return run_cli(engine, commands)


if __name__ == "__main__":
    sys.exit(main())
