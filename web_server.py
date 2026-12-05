"""文字与通话入口：近黑陪伴前端 + POST/SSE。"""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from session import Session
from web_audio import pcm16_from_wav
from web_hub import Hub, HubPlayer

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"


class TurnBody(BaseModel):
    text: str = Field(min_length=1)


class PlayActionBody(BaseModel):
    action: str = Field(min_length=1)
    text: str = ""
    play: str = ""
    positions: list[int] = Field(default_factory=list)
    seed: int | None = None


class PlayTtsBody(BaseModel):
    text: str = Field(min_length=1)
    play: str = ""


class PlayEventBody(BaseModel):
    name: str = Field(min_length=1)
    detail: dict[str, Any] = Field(default_factory=dict)
    play: str = ""
    stage: str = ""


class AppState:
    def __init__(self) -> None:
        self.hub = Hub()
        self.session: Session | None = None
        self.engine = None  # play.Engine | None，占卜模式
        self.mode = "fake"
        self.play_reader = ""
        self.play_id = "tarot"
        self.play_generation = 0
        self.turn_lock = asyncio.Lock()


state = AppState()


async def _build_live_session(player: HubPlayer, system_prompt: str) -> Session:
    from live_smoke import resolve_model
    from providers.config import load_settings
    from providers.fake import NullAsr
    from providers.openlux_llm import OpenluxLlm
    from providers.openlux_tts import OpenluxTts

    settings = load_settings()
    model = await resolve_model(
        settings.llm_base_url, settings.llm_api_key, settings.llm_model
    )
    print(
        f"LLM model={model} TTS={settings.tts_model} voice={settings.tts_voice} speed={settings.tts_speed}",
        flush=True,
    )
    return Session(
        NullAsr(),
        OpenluxLlm(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=model,
            enable_thinking=settings.llm_enable_thinking,
        ),
        OpenluxTts(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            model=settings.tts_model,
            voice=settings.tts_voice,
            speed=settings.tts_speed,
            instructions=settings.tts_instructions,
        ),
        player,
        log_path=ROOT / "runs" / "web_turns.jsonl",
        system_prompt=system_prompt,
        on_text_delta=state.hub.on_text_delta,
        on_user_text=state.hub.on_user_text,
    )


def _build_fake_session(player: HubPlayer, system_prompt: str) -> Session:
    from providers.fake import FakeAsr, FakeLlm, FakeTts

    return Session(
        FakeAsr(),
        FakeLlm("嗯。我在听。有什么想说的吗？"),
        FakeTts(),
        player,
        log_path=ROOT / "runs" / "web_turns.jsonl",
        system_prompt=system_prompt,
        on_text_delta=state.hub.on_text_delta,
        on_user_text=state.hub.on_user_text,
    )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    from play.web_session import build_play_engine, play_enabled

    system_prompt = os.getenv(
        "SYSTEM_PROMPT",
        "你是 Evanescia，语气轻松自然，用简体中文短句回复，像面对面聊天。",
    )
    player = HubPlayer(state.hub)
    use_fake = os.getenv("YAE_WEB_FAKE", "").strip().lower() in {"1", "true", "yes"}

    if play_enabled():
        prefer_llm = not use_fake
        state.engine, state.play_reader = await build_play_engine(prefer_llm=prefer_llm)
        state.mode = "play"
        print(
            f"web server mode=play reader={state.play_reader}",
            flush=True,
        )
    elif use_fake:
        state.session = _build_fake_session(player, system_prompt)
        state.mode = "fake"
        print(f"web server mode={state.mode}", flush=True)
    else:
        try:
            state.session = await _build_live_session(player, system_prompt)
            state.mode = "live"
        except Exception as exc:
            print(f"真实接口不可用，改用假链路: {exc}", flush=True)
            state.session = _build_fake_session(player, system_prompt)
            state.mode = "fake"
        print(f"web server mode={state.mode}", flush=True)
    yield


app = FastAPI(title="Yae voice web", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=FRONTEND), name="static")


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(FRONTEND / "index.html")


@app.get("/rite")
async def rite_page() -> FileResponse:
    return FileResponse(FRONTEND / "rite" / "index.html")


async def _ensure_play_engine() -> None:
    """仪式页可懒加载编排核（不强制启动时就设 YAE_WEB_PLAY）。"""
    if state.engine is not None:
        return
    from play.web_session import build_play_engine, prefer_llm_from_env

    state.engine, state.play_reader = await build_play_engine(
        prefer_llm=prefer_llm_from_env(),
        play=state.play_id or "tarot",
    )
    state.mode = "play"
    state.play_generation = 0
    print(f"web server mode=play reader={state.play_reader} (lazy)", flush=True)


@app.get("/api/health")
async def health() -> dict[str, Any]:
    payload: dict[str, Any] = {"ok": True, "mode": state.mode}
    if state.engine is not None:
        payload["play_reader"] = state.play_reader
        payload["stage"] = state.engine.stage.value
    return payload


@app.post("/api/session/reset")
async def reset_session() -> dict[str, bool]:
    from play.web_session import build_play_engine, play_enabled

    session = state.session
    if session is not None:
        task = session._task
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
        session.history.clear()
    if play_enabled():
        use_fake = os.getenv("YAE_WEB_FAKE", "").strip().lower() in {
            "1",
            "true",
            "yes",
        }
        state.engine, state.play_reader = await build_play_engine(
            prefer_llm=not use_fake
        )
        state.play_generation = 0
    return {"ok": True}


def _sse(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _sse_response(stream: AsyncIterator[str]) -> StreamingResponse:
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def _stream_turn(
    request: Request,
    *,
    text: str | None = None,
    audio: bytes | None = None,
    input_kind: str,
) -> AsyncIterator[str]:
    session = state.session
    if session is None:
        yield _sse({"type": "error", "message": "session not ready"})
        return

    async with state.turn_lock:
        predicted = session.generation + 1
        relay = await state.hub.attach(predicted)
        if audio is not None:
            generation = await session.begin_audio(audio)
        else:
            generation = await session.begin_text(text or "")
        if generation != predicted:
            relay = await state.hub.attach(generation)

    async def watch() -> None:
        cancelled = session.generation != generation
        try:
            await session._await_generation(generation)
        except asyncio.CancelledError:
            cancelled = True
        except Exception as exc:
            await relay.publish(
                {"type": "error", "message": f"{type(exc).__name__}: {exc}"}
            )
            await relay.close()
            return
        if session.generation != generation:
            cancelled = True
        if session.last_error and not cancelled:
            await relay.publish({"type": "error", "message": session.last_error})
        else:
            await relay.publish({"type": "cancelled" if cancelled else "done"})
        await relay.close()

    watcher = asyncio.create_task(watch())
    yield _sse({"type": "start", "generation": generation, "input": input_kind})
    try:
        while True:
            if await request.is_disconnected():
                break
            try:
                item = await asyncio.wait_for(relay.queue.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            if item is None:
                break
            yield _sse(item)
            if item.get("type") in {"done", "cancelled", "error"}:
                break
    finally:
        task = session._task
        if session.generation == generation and task is not None and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
            await session.player.stop()
        if not watcher.done():
            watcher.cancel()
            try:
                await watcher
            except asyncio.CancelledError:
                pass


async def _stream_play_turn(request: Request, text: str) -> AsyncIterator[str]:
    from play.web_session import turn_to_sse_events

    engine = state.engine
    if engine is None:
        yield _sse({"type": "error", "message": "play engine not ready"})
        return

    async with state.turn_lock:
        state.play_generation += 1
        generation = state.play_generation
        lines: list[str] = []
        if not engine._started:
            boot = await engine.start()
            lines.extend(boot.assistant_texts)
            turn = boot
            if text.strip():
                turn = await engine.handle_user(text)
                lines.extend(turn.assistant_texts)
        else:
            turn = await engine.handle_user(text)
            lines = list(turn.assistant_texts)
        # 把本轮要说的话收成一条，方便前端一个气泡展示
        turn.assistant_texts = [line for line in lines if line]

    yield _sse({"type": "start", "generation": generation, "input": "text"})
    if await request.is_disconnected():
        return
    for event in turn_to_sse_events(turn, generation=generation):
        yield _sse(event)
    yield _sse({"type": "done", "generation": generation})


def _resolve_seed(raw: int | None = None, query: str = "") -> int | None:
    if raw is not None:
        return int(raw)
    text = (query or "").strip()
    if text:
        try:
            return int(text)
        except ValueError:
            return None
    env = os.getenv("YAE_PLAY_SEED", "").strip()
    if not env:
        return None
    try:
        return int(env)
    except ValueError:
        return None


@app.post("/api/play/start")
async def play_start(play: str = "", seed: str = "") -> dict[str, Any]:
    from play.web_session import build_play_engine, prefer_llm_from_env, turn_to_json

    chosen = (play or "tarot").strip() or "tarot"
    state.play_id = chosen
    demo_seed = _resolve_seed(query=seed)
    async with state.turn_lock:
        state.engine, state.play_reader = await build_play_engine(
            prefer_llm=prefer_llm_from_env(),
            play=chosen,
            seed=demo_seed,
        )
        state.mode = "play"
        state.play_generation += 1
        generation = state.play_generation
        assert state.engine is not None
        turn = await state.engine.start()
    return turn_to_json(turn, generation=generation, reader=state.play_reader)


@app.post("/api/play/action")
async def play_action(body: PlayActionBody) -> dict[str, Any]:
    from play.web_session import (
        apply_play_action,
        build_play_engine,
        prefer_llm_from_env,
        turn_to_json,
    )

    await _ensure_play_engine()
    assert state.engine is not None
    action = body.action.strip().lower()
    async with state.turn_lock:
        if action == "restart":
            chosen = (body.play or state.play_id or "tarot").strip() or "tarot"
            state.play_id = chosen
            state.engine, state.play_reader = await build_play_engine(
                prefer_llm=prefer_llm_from_env(),
                play=chosen,
                seed=_resolve_seed(body.seed),
            )
            state.play_generation += 1
            generation = state.play_generation
            turn = await state.engine.start()
            return turn_to_json(
                turn, generation=generation, reader=state.play_reader
            )
        state.play_generation += 1
        generation = state.play_generation
        try:
            turn = await apply_play_action(
                state.engine,
                action=action,
                text=body.text,
                positions=list(body.positions),
            )
        except ValueError as exc:
            snap = turn_to_json(
                state.engine._snapshot([str(exc)]),
                generation=generation,
                reader=state.play_reader,
            )
            snap["error"] = str(exc)
            snap["recoverable"] = True
            return snap
        except Exception as exc:  # noqa: BLE001 — 把现场快照带回前端，避免丢局
            snap = turn_to_json(
                state.engine._snapshot([f"这一步没完成：{exc}"]),
                generation=generation,
                reader=state.play_reader,
            )
            snap["error"] = f"这一步没完成：{exc}"
            snap["recoverable"] = True
            return snap
        return turn_to_json(
            turn, generation=generation, reader=state.play_reader
        )


@app.get("/api/play/state")
async def play_state() -> dict[str, Any]:
    from play.web_session import turn_to_json

    await _ensure_play_engine()
    assert state.engine is not None
    return turn_to_json(
        state.engine._snapshot([]),
        generation=state.play_generation,
        reader=state.play_reader,
    )


@app.post("/api/play/audio")
async def play_audio(request: Request) -> JSONResponse:
    """麦克风 wav → 转写（优先 OpenLux 音频直送）。前端可直送问询。"""
    from play.speech import AsrUnavailable, transcribe_pcm

    raw = await request.body()
    if len(raw) > 8_000_000:
        return JSONResponse({"error": "录音太大"}, status_code=400)
    try:
        pcm = pcm16_from_wav(raw)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    try:
        transcript, asr_ms = await transcribe_pcm(pcm)
    except AsrUnavailable as exc:
        return JSONResponse({"error": str(exc), "asr_ms": 0}, status_code=503)
    except Exception as exc:
        return JSONResponse({"error": f"转写失败：{exc}"}, status_code=502)
    if not transcript:
        return JSONResponse({"error": "没有听清", "asr_ms": asr_ms}, status_code=400)
    return JSONResponse({"transcript": transcript, "asr_ms": asr_ms})


@app.post("/api/play/tts")
async def play_tts(body: PlayTtsBody) -> JSONResponse:
    """问询朗读单独请求，不堵状态机。"""
    from play.speech import synthesize_lines

    _ = body.play
    audio, elapsed = await synthesize_lines([body.text])
    if not audio:
        return JSONResponse({"error": "朗读失败"}, status_code=502)
    return JSONResponse({"tts_b64": audio, "tts_ms": elapsed})


@app.post("/api/play/event")
async def play_event(body: PlayEventBody) -> dict[str, bool]:
    """前端漏斗事件，追加到 runs/play_turns.jsonl。"""
    import json
    from pathlib import Path

    path = ROOT / "runs" / "play_turns.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "kind": "client_event",
        "name": body.name,
        "detail": body.detail,
        "play": body.play or state.play_id,
        "stage": body.stage,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"ok": True}


@app.post("/api/turns")
async def create_turn(body: TurnBody, request: Request) -> StreamingResponse:
    text = body.text.strip()
    if not text:
        return _sse_response(iter([_sse({"type": "error", "message": "empty text"})]))
    if state.mode == "play" or state.engine is not None:
        return _sse_response(_stream_play_turn(request, text))
    return _sse_response(_stream_turn(request, text=text, input_kind="text"))


@app.post("/api/turns/audio")
async def create_audio_turn(request: Request) -> StreamingResponse:
    if state.mode == "play":
        return _sse_response(
            iter([_sse({"type": "error", "message": "占卜模式暂只支持文字"})])
        )
    raw = await request.body()
    if len(raw) > 8_000_000:
        return _sse_response(iter([_sse({"type": "error", "message": "录音太大"})]))
    try:
        pcm = pcm16_from_wav(raw)
    except ValueError as exc:
        return _sse_response(iter([_sse({"type": "error", "message": str(exc)})]))
    return _sse_response(_stream_turn(request, audio=pcm, input_kind="audio"))


def main() -> None:
    import uvicorn

    uvicorn.run(
        "web_server:app",
        host=os.getenv("YAE_WEB_HOST", "127.0.0.1"),
        port=int(os.getenv("YAE_WEB_PORT", "8787")),
        reload=False,
    )


if __name__ == "__main__":
    main()
