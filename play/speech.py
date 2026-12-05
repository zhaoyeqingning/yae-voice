"""仪式页专用的转写和问询朗读。不走闲聊链路。"""

from __future__ import annotations

import base64
import io
import os
import time
import wave

from providers.fake import FakeTts


def use_fake_speech() -> bool:
    for name in ("YAE_WEB_FAKE", "YAE_PLAY_TEMPLATE"):
        if os.getenv(name, "").strip().lower() in {"1", "true", "yes"}:
            return True
    return False


def xfyun_ready() -> bool:
    return all(
        os.getenv(name, "").strip()
        for name in ("XFYUN_APPID", "XFYUN_API_KEY", "XFYUN_API_SECRET")
    )


def pcm16_to_wav(pcm: bytes, sample_rate: int) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm)
    return buffer.getvalue()


class AsrUnavailable(RuntimeError):
    """假链路或未配置讯飞时，不假装听懂。"""


_LLM_TRANSCRIBE_PROMPT = (
    "只输出用户说的原话转写，一行即可；简体中文；不要解释、不要加引号、不要回复。"
)


def llm_audio_available() -> bool:
    """OpenLux 多模态 LLM 可直送音频时可用。"""
    if use_fake_speech():
        return False
    try:
        from providers.config import load_settings

        return bool(load_settings().llm_api_key.strip())
    except Exception:
        return False


def asr_available() -> bool:
    """仪式页语音入口：注入文案、LLM 音频，或讯飞。"""
    if os.getenv("YAE_RITE_ASR_TEXT", "").strip():
        return True
    if use_fake_speech():
        return False
    return llm_audio_available() or xfyun_ready()


async def _transcribe_via_llm(pcm: bytes, sample_rate: int = 16000) -> str:
    from providers.config import load_settings
    from providers.openlux_llm import OpenluxLlm

    settings = load_settings()
    llm = OpenluxLlm(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        enable_thinking=settings.llm_enable_thinking,
    )
    parts: list[str] = []
    async for delta in llm.stream(
        [],
        "",
        user_audio=pcm,
        audio_sample_rate=sample_rate,
        audio_text_prompt=_LLM_TRANSCRIBE_PROMPT,
    ):
        parts.append(delta)
    blob = "".join(parts).strip()
    for line in blob.splitlines():
        text = line.strip().strip("「」\"'")
        if text:
            return text
    return blob


async def transcribe_pcm(pcm: bytes) -> tuple[str, int]:
    """返回 (文本, 毫秒)。优先 OpenLux 音频直送；否则讯飞 / 注入文案。"""
    started = time.perf_counter()
    override = os.getenv("YAE_RITE_ASR_TEXT", "").strip()
    if override:
        text = override
    elif use_fake_speech():
        raise AsrUnavailable("未配置语音转写，请改用打字，或设置讯飞密钥 / YAE_RITE_ASR_TEXT")
    elif llm_audio_available():
        try:
            text = await _transcribe_via_llm(pcm)
        except Exception as exc:
            if xfyun_ready():
                from providers.config import load_settings
                from providers.xfyun_asr import XfyunAsr

                settings = load_settings()
                text = await XfyunAsr(
                    app_id=settings.xfyun_app_id,
                    api_key=settings.xfyun_api_key,
                    api_secret=settings.xfyun_api_secret,
                ).transcribe(pcm)
            else:
                raise AsrUnavailable(f"语音直送失败：{exc}") from exc
    elif xfyun_ready():
        from providers.config import load_settings
        from providers.xfyun_asr import XfyunAsr

        settings = load_settings()
        text = await XfyunAsr(
            app_id=settings.xfyun_app_id,
            api_key=settings.xfyun_api_key,
            api_secret=settings.xfyun_api_secret,
        ).transcribe(pcm)
    else:
        raise AsrUnavailable("未配置语音转写，请改用打字，或设置讯飞密钥 / YAE_RITE_ASR_TEXT")
    elapsed = max(0, int((time.perf_counter() - started) * 1000))
    return (text or "").strip(), elapsed


async def synthesize_lines(lines: list[str]) -> tuple[str, int]:
    """问询阶段把占卜师的话合成 wav（base64）。失败时回落静音。"""
    text = " ".join(line.strip() for line in lines if line and line.strip())
    if not text:
        return "", 0
    started = time.perf_counter()
    if use_fake_speech():
        tts = FakeTts()
        pcm = await tts.synthesize(text)
        rate = tts.sample_rate
    else:
        try:
            from providers.config import load_settings
            from providers.openlux_tts import OpenluxTts

            settings = load_settings()
            tts = OpenluxTts(
                api_key=settings.llm_api_key,
                base_url=settings.llm_base_url,
                model=settings.tts_model,
                voice=settings.tts_voice,
                speed=settings.tts_speed,
                instructions=settings.tts_instructions,
            )
            pcm = await tts.synthesize(text)
            rate = tts.sample_rate
        except Exception:
            tts = FakeTts()
            pcm = await tts.synthesize(text)
            rate = tts.sample_rate
    if not pcm:
        return "", 0
    encoded = base64.b64encode(pcm16_to_wav(pcm, rate)).decode("ascii")
    elapsed = max(0, int((time.perf_counter() - started) * 1000))
    return encoded, elapsed
