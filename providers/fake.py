"""没有密钥时使用的转写、模型和合成。"""

from __future__ import annotations

import asyncio

from ports import silence_pcm


class FakeAsr:
    def __init__(self, text: str = "今天天气不错。") -> None:
        self.text = text

    async def transcribe(self, audio: bytes) -> str:
        await asyncio.sleep(0)
        return self.text


class NullAsr:
    """占位：Session 仍接收 Asr，但主链路不应再调用转写。"""

    async def transcribe(self, audio: bytes) -> str:
        raise RuntimeError("本链路已去掉 ASR，不应调用 transcribe")


class FakeLlm:
    def __init__(
        self,
        text: str = "你好。我在，刚才那句已经听到了。",
        delay: float = 0,
        *,
        audio_text: str | None = None,
    ) -> None:
        self.text = text
        # 音频轮默认：首行转写 + 空行 + 回复
        self.audio_text = (
            audio_text
            if audio_text is not None
            else "今天天气不错。\n\n你好。我在，刚才那句已经听到了。"
        )
        self.delay = delay
        self.done = False
        self.seen_user: str | None = None
        self.seen_history: list[dict[str, str]] | None = None
        self.seen_system: str | None = None
        self.seen_audio: bytes | None = None
        self.seen_audio_rate: int | None = None

    async def stream(
        self,
        history: list[dict[str, str]],
        user_text: str,
        *,
        system_prompt: str = "",
        user_audio: bytes | None = None,
        audio_sample_rate: int = 16000,
    ):
        self.seen_user = user_text
        self.seen_history = list(history)
        self.seen_system = system_prompt
        self.seen_audio = user_audio
        self.seen_audio_rate = audio_sample_rate if user_audio is not None else None
        outgoing = self.audio_text if user_audio is not None else self.text
        try:
            for char in outgoing:
                await asyncio.sleep(self.delay)
                yield char
        finally:
            self.done = True


class FakeTts:
    def __init__(self) -> None:
        self.texts: list[str] = []
        self.sample_rate = 24000

    async def synthesize(self, text: str) -> bytes:
        self.texts.append(text)
        await asyncio.sleep(0)
        return silence_pcm()
