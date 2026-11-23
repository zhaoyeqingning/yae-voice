"""把占卜 Engine 接到网页 SSE。"""

from __future__ import annotations

import os
from typing import Any

from play.engine import Engine, TurnResult
from play.playbooks import DivinationPlaybook
from play.reading import LlmReader, ReadingProvider, TemplateReader


async def build_play_engine(*, prefer_llm: bool) -> tuple[Engine, str]:
    """返回 (engine, reader_label)。"""
    reader: ReadingProvider = TemplateReader()
    label = "template"
    if prefer_llm:
        try:
            from live_smoke import resolve_model
            from providers.config import load_settings
            from providers.openlux_llm import OpenluxLlm

            settings = load_settings()
            model = await resolve_model(
                settings.llm_base_url, settings.llm_api_key, settings.llm_model
            )
            llm = OpenluxLlm(
                base_url=settings.llm_base_url,
                api_key=settings.llm_api_key,
                model=model,
                enable_thinking=settings.llm_enable_thinking,
            )
            reader = LlmReader(llm)
            label = f"llm:{model}"
        except Exception as exc:
            print(f"玩法 LLM 不可用，解读改用模板: {exc}", flush=True)
            reader = TemplateReader()
            label = "template"
    return Engine(DivinationPlaybook(), reader=reader), label


def play_enabled() -> bool:
    return os.getenv("YAE_WEB_PLAY", "").strip().lower() in {"1", "true", "yes"}


def turn_to_sse_events(turn: TurnResult, *, generation: int) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = [
        {
            "type": "play.stage",
            "generation": generation,
            "stage": turn.stage.value,
            "slots": turn.slots,
            "done": turn.done,
        }
    ]
    text = "\n".join(line for line in turn.assistant_texts if line).strip()
    if text:
        events.append(
            {"type": "text.delta", "generation": generation, "delta": text}
        )
    return events
