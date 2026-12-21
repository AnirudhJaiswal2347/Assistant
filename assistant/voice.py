"""Voice synthesis (TTS) and optional CLI speech helpers for JARVIS."""

from __future__ import annotations

import asyncio
import ctypes
import logging
import os
import platform
import re
import tempfile
import uuid
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_VOICE = "en-GB-RyanNeural"

_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_CODE_BLOCK_RE = re.compile(r"```[\s\S]*?```")
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_MD_SYMBOLS_RE = re.compile(r"[*_~#>|]+")
_WHITESPACE_RE = re.compile(r"\s+")


class VoiceError(RuntimeError):
    """Raised when an optional voice operation cannot proceed."""


def clean_text_for_speech(text: str) -> str:
    """Strip markdown formatting so spoken output sounds natural."""
    cleaned = _CODE_BLOCK_RE.sub(" I have omitted a code block from speech. ", text)
    cleaned = _MD_LINK_RE.sub(r"\1", cleaned)
    cleaned = _INLINE_CODE_RE.sub(r"\1", cleaned)
    cleaned = _MD_SYMBOLS_RE.sub(" ", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned)
    return cleaned.strip()


def _select_british_pyttsx3_voice(engine: object) -> None:
    """Best-effort selection of an English (preferably British) offline voice."""
    try:
        voices = engine.getProperty("voices")  # type: ignore[attr-defined]
    except Exception:
        return

    best_id: str | None = None
    fallback_en_id: str | None = None
    for voice in voices or []:
        name = str(getattr(voice, "name", "")).lower()
        vid = str(getattr(voice, "id", "")).lower()
        if any(tag in name or tag in vid for tag in ("en-gb", "en_gb", "hazel", "george", "ryan", "british")):
            best_id = getattr(voice, "id", None)
            break
        if fallback_en_id is None and ("en-" in vid or "en_" in vid or "english" in name):
            fallback_en_id = getattr(voice, "id", None)

    chosen = best_id or fallback_en_id
    if chosen:
        try:
            engine.setProperty("voice", chosen)  # type: ignore[attr-defined]
        except Exception:
            pass


def _synthesize_pyttsx3_bytes(text: str) -> bytes | None:
    """Generate WAV bytes offline using pyttsx3."""
    try:
        import pyttsx3
    except ImportError:
        return None

    temp_path = Path(tempfile.gettempdir()) / f"jarvis_tts_{uuid.uuid4().hex}.wav"
    try:
        engine = pyttsx3.init()
        _select_british_pyttsx3_voice(engine)
        engine.setProperty("rate", 178)
        engine.save_to_file(text, str(temp_path))
        engine.runAndWait()
        engine.stop()
        if temp_path.is_file() and temp_path.stat().st_size > 0:
            return temp_path.read_bytes()
        return None
    except Exception as exc:
        logger.debug("pyttsx3 synthesis failed: %s", exc)
        return None
    finally:
        try:
            if temp_path.exists():
                temp_path.unlink()
        except OSError:
            pass


def _play_mp3_windows(mp3_path: Path) -> bool:
    """Play an MP3 file on Windows using the built-in winmm MCI API."""
    if platform.system() != "Windows":
        return False

    alias = f"jarvis_{uuid.uuid4().hex[:8]}"
    mci = ctypes.windll.winmm.mciSendStringW
    try:
        if mci(f'open "{mp3_path}" type mpegvideo alias {alias}', None, 0, 0) != 0:
            return False
        mci(f"play {alias} wait", None, 0, 0)
        return True
    except Exception as exc:
        logger.debug("Windows MCI playback failed: %s", exc)
        return False
    finally:
        try:
            mci(f"close {alias}", None, 0, 0)
        except Exception:
            pass


def _speak_pyttsx3_direct(text: str) -> bool:
    """Speak directly through the local speakers using offline pyttsx3."""
    try:
        import pyttsx3
    except ImportError:
        return False

    try:
        engine = pyttsx3.init()
        _select_british_pyttsx3_voice(engine)
        engine.setProperty("rate", 178)
        engine.say(text)
        engine.runAndWait()
        engine.stop()
        return True
    except Exception as exc:
        logger.debug("pyttsx3 direct speech failed: %s", exc)
        return False


class VoiceSynthesizer:
    """Manages JARVIS speech output with Edge TTS primary and pyttsx3 fallback."""

    def __init__(
        self,
        voice_name: str = DEFAULT_VOICE,
        *,
        muted: bool = False,
    ) -> None:
        self.voice_name = voice_name.strip() or DEFAULT_VOICE
        self._muted = muted

    @property
    def muted(self) -> bool:
        """Return whether speech output is currently muted."""
        return self._muted

    def set_muted(self, muted: bool) -> bool:
        """Explicitly mute or unmute speech output."""
        self._muted = bool(muted)
        return self._muted

    def toggle_mute(self) -> bool:
        """Flip mute state and return the new value."""
        self._muted = not self._muted
        return self._muted

    async def _synthesize_edge_bytes(self, text: str) -> bytes | None:
        try:
            import edge_tts
        except ImportError:
            return None

        try:
            communicate = edge_tts.Communicate(text=text, voice=self.voice_name)
            chunks: list[bytes] = []
            async for chunk in communicate.stream():
                if chunk.get("type") == "audio" and chunk.get("data"):
                    chunks.append(chunk["data"])
            audio = b"".join(chunks)
            return audio if audio else None
        except Exception as exc:
            logger.debug("edge-tts synthesis failed: %s", exc)
            return None

    async def synthesize_bytes(self, text: str) -> tuple[bytes, str] | None:
        """Synthesize text into `(audio_bytes, media_type)` or `None` if muted/unavailable."""
        if self._muted:
            return None

        spoken = clean_text_for_speech(text)
        if not spoken:
            return None

        edge_audio = await self._synthesize_edge_bytes(spoken)
        if edge_audio:
            return edge_audio, "audio/mpeg"

        offline_audio = await asyncio.to_thread(_synthesize_pyttsx3_bytes, spoken)
        if offline_audio:
            return offline_audio, "audio/wav"

        return None

    def speak_cli(self, text: str) -> bool:
        """Speak a reply aloud in CLI mode (Edge TTS on Windows -> pyttsx3 fallback)."""
        if self._muted:
            return False

        spoken = clean_text_for_speech(text)
        if not spoken:
            return False

        if platform.system() == "Windows":
            temp_path: Path | None = None
            try:
                audio = asyncio.run(self._synthesize_edge_bytes(spoken))
                if audio:
                    fd, raw_path = tempfile.mkstemp(prefix="jarvis_cli_", suffix=".mp3")
                    os.close(fd)
                    temp_path = Path(raw_path)
                    temp_path.write_bytes(audio)
                    if _play_mp3_windows(temp_path):
                        return True
            except Exception as exc:
                logger.debug("CLI edge-tts playback failed: %s", exc)
            finally:
                if temp_path is not None:
                    try:
                        if temp_path.exists():
                            temp_path.unlink()
                    except OSError:
                        pass

        return _speak_pyttsx3_direct(spoken)


def listen_once(timeout: float = 6.0, phrase_time_limit: float = 12.0) -> str:
    """Capture one utterance from the default microphone if optional STT packages exist.

    Requires `SpeechRecognition` and `PyAudio` to be installed manually; for
    zero-dependency push-to-talk, use the Web HUD's browser Web Speech API.
    """
    try:
        import speech_recognition as sr
    except ImportError as exc:
        raise VoiceError(
            "CLI microphone input requires optional packages `SpeechRecognition` "
            "and `PyAudio`. For built-in push-to-talk, run the Web HUD (`python server.py`)."
        ) from exc

    recognizer = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            audio = recognizer.listen(
                source,
                timeout=timeout,
                phrase_time_limit=phrase_time_limit,
            )
    except Exception as exc:
        raise VoiceError(f"Microphone capture failed: {exc}") from exc

    try:
        return recognizer.recognize_google(audio).strip()
    except sr.UnknownValueError:
        return ""
    except sr.RequestError as exc:
        raise VoiceError(f"Speech recognition service unavailable: {exc}") from exc
