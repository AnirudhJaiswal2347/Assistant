"""Modular package for the JARVIS personal AI assistant."""

from assistant.commands import (
    CommandContext,
    CommandRegistry,
    CommandResult,
    build_default_registry,
)
from assistant.config import Settings, load_settings
from assistant.engine import EngineReply, JarvisEngine, JarvisError, ToolCallRecord
from assistant.tools import (
    SUPPORTED_APPS,
    get_default_tools,
    get_system_stats,
    open_application,
    open_website,
)
from assistant.voice import DEFAULT_VOICE, VoiceError, VoiceSynthesizer

__all__ = [
    "CommandContext",
    "CommandRegistry",
    "CommandResult",
    "DEFAULT_VOICE",
    "EngineReply",
    "JarvisEngine",
    "JarvisError",
    "SUPPORTED_APPS",
    "Settings",
    "ToolCallRecord",
    "VoiceError",
    "VoiceSynthesizer",
    "build_default_registry",
    "get_default_tools",
    "get_system_stats",
    "load_settings",
    "open_application",
    "open_website",
]
