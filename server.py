"""FastAPI backend serving the JARVIS v0.2 Web HUD."""

from __future__ import annotations

import asyncio
import random
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from assistant import (
    SUPPORTED_APPS,
    JarvisEngine,
    JarvisError,
    Settings,
    VoiceSynthesizer,
    get_default_tools,
    get_system_stats,
    load_settings,
)
from prompts import BOOT_GREETING, CLEAR_CONFIRMATIONS

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"


@dataclass
class AppState:
    settings: Settings
    engine: JarvisEngine
    voice: VoiceSynthesizer
    lock: asyncio.Lock


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)


class ChatToolCall(BaseModel):
    name: str
    args: dict[str, Any] = Field(default_factory=dict)
    ok: bool | None = None


class ChatResponse(BaseModel):
    reply: str
    tool_calls: list[ChatToolCall] = Field(default_factory=list)
    message_count: int
    cleared: bool = False
    muted: bool


class ClearResponse(BaseModel):
    reply: str
    message_count: int


class TtsRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)


class MuteRequest(BaseModel):
    muted: bool | None = None


class VoiceStatusResponse(BaseModel):
    muted: bool
    voice: str


def _extract_ok_flag(result: Any) -> bool | None:
    if isinstance(result, dict) and "ok" in result:
        return bool(result["ok"])
    if isinstance(result, dict) and "result" in result and isinstance(result["result"], dict):
        inner = result["result"]
        if "ok" in inner:
            return bool(inner["ok"])
    return None


def _build_state() -> AppState:
    settings = load_settings()
    engine = JarvisEngine(settings, tools=get_default_tools())
    voice = VoiceSynthesizer(voice_name=settings.voice, muted=False)
    return AppState(settings=settings, engine=engine, voice=voice, lock=asyncio.Lock())


@asynccontextmanager
async def lifespan(application: FastAPI):
    application.state.jarvis = _build_state()
    yield


app = FastAPI(title="JARVIS v0.2", version="0.2.0", lifespan=lifespan)

if WEB_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


def _get_state() -> AppState:
    state: AppState | None = getattr(app.state, "jarvis", None)
    if state is None:
        state = _build_state()
        app.state.jarvis = state
    return state


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    index_path = WEB_DIR / "index.html"
    if not index_path.is_file():
        raise HTTPException(status_code=404, detail="Web HUD files not found.")
    return FileResponse(index_path)


@app.get("/api/health")
async def health() -> dict[str, Any]:
    state = _get_state()
    return {
        "status": "ok",
        "version": "0.2.0",
        "model": state.engine.model,
        "voice": state.voice.voice_name,
        "muted": state.voice.muted,
        "tools": list(state.engine.tool_names),
        "supported_apps": list(SUPPORTED_APPS),
        "message_count": state.engine.message_count,
        "greeting": BOOT_GREETING,
    }


@app.get("/api/stats")
async def stats() -> dict[str, Any]:
    return await asyncio.to_thread(get_system_stats)


@app.post("/api/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest) -> ChatResponse:
    user_message = payload.message.strip()
    if not user_message:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    state = _get_state()

    if user_message.lower() == "/clear":
        async with state.lock:
            state.engine.reset()
        return ChatResponse(
            reply=random.choice(CLEAR_CONFIRMATIONS),
            tool_calls=[],
            message_count=0,
            cleared=True,
            muted=state.voice.muted,
        )

    async with state.lock:
        try:
            engine_reply = await asyncio.to_thread(
                state.engine.send_with_meta, user_message
            )
        except JarvisError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        message_count = state.engine.message_count

    tool_calls = [
        ChatToolCall(
            name=call.name,
            args=call.args,
            ok=_extract_ok_flag(call.result),
        )
        for call in engine_reply.tool_calls
    ]

    return ChatResponse(
        reply=engine_reply.text,
        tool_calls=tool_calls,
        message_count=message_count,
        muted=state.voice.muted,
    )


@app.post("/api/clear", response_model=ClearResponse)
async def clear_memory() -> ClearResponse:
    state = _get_state()
    async with state.lock:
        state.engine.reset()
    return ClearResponse(
        reply=random.choice(CLEAR_CONFIRMATIONS),
        message_count=0,
    )


@app.get("/api/voice", response_model=VoiceStatusResponse)
async def voice_status() -> VoiceStatusResponse:
    state = _get_state()
    return VoiceStatusResponse(muted=state.voice.muted, voice=state.voice.voice_name)


@app.post("/api/voice/mute", response_model=VoiceStatusResponse)
async def set_voice_mute(payload: MuteRequest | None = None) -> VoiceStatusResponse:
    state = _get_state()
    if payload is None or payload.muted is None:
        muted = state.voice.toggle_mute()
    else:
        muted = state.voice.set_muted(payload.muted)
    return VoiceStatusResponse(muted=muted, voice=state.voice.voice_name)


@app.post("/api/tts")
async def synthesize_speech(payload: TtsRequest) -> Response:
    state = _get_state()
    if state.voice.muted:
        return Response(status_code=204)

    result = await state.voice.synthesize_bytes(payload.text)
    if result is None:
        return Response(status_code=204)

    audio_bytes, media_type = result
    return Response(
        content=audio_bytes,
        media_type=media_type,
        headers={"Cache-Control": "no-store"},
    )


def main() -> None:
    """Start the Uvicorn server using `.env` host/port settings."""
    settings = load_settings()
    print(f"Starting JARVIS v0.2 Web HUD at http://{settings.host}:{settings.port}")
    uvicorn.run(
        "server:app",
        host=settings.host,
        port=settings.port,
        reload=False,
    )


if __name__ == "__main__":
    main()
