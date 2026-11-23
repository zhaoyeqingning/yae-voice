"""OpenluxLlm：文本与音频输入都能组出请求；PCM 会打成 wav。"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import wave

import httpx

from providers.openlux_llm import AUDIO_TURN_PROMPT, OpenluxLlm, pcm16le_to_wav


def test_pcm16le_to_wav_is_16k_mono():
    pcm = b"\x01\x00\x02\x00\x03\x00\x04\x00"
    raw = pcm16le_to_wav(pcm, 16000)
    with wave.open(io.BytesIO(raw), "rb") as handle:
        assert handle.getnchannels() == 1
        assert handle.getsampwidth() == 2
        assert handle.getframerate() == 16000
        assert handle.readframes(handle.getnframes()) == pcm


def test_stream_text_posts_plain_user_content(monkeypatch):
    async def scenario() -> None:
        captured: dict = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["body"] = json.loads(request.content.decode("utf-8"))
            sse = (
                'data: {"choices":[{"delta":{"content":"好。"}}]}\n\n'
                "data: [DONE]\n\n"
            )
            return httpx.Response(
                200,
                content=sse.encode("utf-8"),
                headers={"content-type": "text/event-stream"},
            )

        transport = httpx.MockTransport(handler)
        real_client = httpx.AsyncClient

        def fake_client(*args, **kwargs):
            kwargs["transport"] = transport
            return real_client(*args, **kwargs)

        monkeypatch.setattr(httpx, "AsyncClient", fake_client)

        llm = OpenluxLlm(
            base_url="https://api.example/v1",
            api_key="k",
            model="gemini-3.7-flash",
        )
        pieces = [piece async for piece in llm.stream([], "在吗")]
        assert "".join(pieces) == "好。"
        assert captured["body"]["model"] == "gemini-3.7-flash"
        assert captured["body"]["messages"][-1] == {
            "role": "user",
            "content": "在吗",
        }

    asyncio.run(scenario())


def test_stream_audio_posts_input_audio_wav(monkeypatch):
    async def scenario() -> None:
        captured: dict = {}
        pcm = b"\x00\x00" * 8

        def handler(request: httpx.Request) -> httpx.Response:
            captured["body"] = json.loads(request.content.decode("utf-8"))
            sse = (
                'data: {"choices":[{"delta":{"content":"转写\\n\\n回复。"}}]}\n\n'
                "data: [DONE]\n\n"
            )
            return httpx.Response(
                200,
                content=sse.encode("utf-8"),
                headers={"content-type": "text/event-stream"},
            )

        transport = httpx.MockTransport(handler)
        real_client = httpx.AsyncClient

        def fake_client(*args, **kwargs):
            kwargs["transport"] = transport
            return real_client(*args, **kwargs)

        monkeypatch.setattr(httpx, "AsyncClient", fake_client)

        llm = OpenluxLlm(
            base_url="https://api.example/v1",
            api_key="k",
            model="gemini-3.7-flash",
        )
        pieces = [
            piece
            async for piece in llm.stream(
                [], "", user_audio=pcm, audio_sample_rate=16000
            )
        ]
        assert "".join(pieces) == "转写\n\n回复。"
        content = captured["body"]["messages"][-1]["content"]
        assert content[0] == {"type": "text", "text": AUDIO_TURN_PROMPT}
        assert content[1]["type"] == "input_audio"
        assert content[1]["input_audio"]["format"] == "wav"
        wav = base64.b64decode(content[1]["input_audio"]["data"])
        with wave.open(io.BytesIO(wav), "rb") as handle:
            assert handle.getframerate() == 16000
            assert handle.readframes(handle.getnframes()) == pcm

    asyncio.run(scenario())
