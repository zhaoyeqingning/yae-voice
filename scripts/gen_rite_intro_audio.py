"""生成仪式页三种玩法的入场提示 wav，供入口进入时直接播放。

用法（在 voice-proto 根目录）:
  python scripts/gen_rite_intro_audio.py
"""

from __future__ import annotations

import asyncio
import io
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from play.speech import pcm16_to_wav  # noqa: E402
from play.themes import DREAM, STICK, TAROT  # noqa: E402
from providers.config import load_settings  # noqa: E402
from providers.openlux_tts import OpenluxTts  # noqa: E402

OUT = ROOT / "frontend" / "rite" / "audio"
THEMES = (TAROT, STICK, DREAM)


async def synth_one(tts: OpenluxTts, theme) -> Path:
    text = f"{theme.disclaimer} {theme.opening}".strip()
    last_err: Exception | None = None
    pcm = b""
    for attempt in range(1, 6):
        try:
            pcm = await tts.synthesize(text)
            if pcm:
                break
            raise RuntimeError(f"{theme.id}: TTS 返回空音频")
        except Exception as exc:  # noqa: BLE001 — 生成脚本需吞上游瞬时错误重试
            last_err = exc
            print(f"{theme.id} attempt {attempt}: {exc}")
            await asyncio.sleep(8 * attempt)
    if not pcm:
        raise RuntimeError(f"{theme.id}: 生成失败") from last_err
    path = OUT / f"intro-{theme.id}.wav"
    path.write_bytes(pcm16_to_wav(pcm, tts.sample_rate))
    with wave.open(io.BytesIO(path.read_bytes()), "rb") as handle:
        frames = handle.getnframes()
        rate = handle.getframerate()
    seconds = frames / float(rate or 1)
    print(f"wrote {path.name}  ({seconds:.1f}s, {path.stat().st_size} bytes)")
    print(f"  text: {text}")
    return path


async def main() -> None:
    settings = load_settings()
    OUT.mkdir(parents=True, exist_ok=True)
    tts = OpenluxTts(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model=settings.tts_model,
        voice=settings.tts_voice,
        speed=settings.tts_speed,
        instructions=settings.tts_instructions,
    )
    for theme in THEMES:
        await synth_one(tts, theme)


if __name__ == "__main__":
    asyncio.run(main())
