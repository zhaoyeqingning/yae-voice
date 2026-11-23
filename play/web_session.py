"""把占卜 Engine 接到网页：SSE 事件与按钮动作。"""

from __future__ import annotations

import os
from typing import Any

from play.coaching import LlmCoach, QuestionCoach, TemplateCoach
from play.engine import Engine, TurnResult
from play.intake import IntakeGuide, LlmIntakeGuide, TemplateIntakeGuide
from play.playbooks import DivinationPlaybook
from play.reading import LlmReader, ReadingProvider, TemplateReader
from play.types import Stage


async def build_play_engine(*, prefer_llm: bool) -> tuple[Engine, str]:
    """返回 (engine, reader_label)。"""
    reader: ReadingProvider = TemplateReader()
    coach: QuestionCoach = TemplateCoach()
    intake: IntakeGuide = TemplateIntakeGuide()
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
            coach = LlmCoach(llm)
            intake = LlmIntakeGuide(llm)
            label = f"llm:{model}"
        except Exception as exc:
            print(f"玩法 LLM 不可用，问询/改写/解读改用模板: {exc}", flush=True)
            reader = TemplateReader()
            coach = TemplateCoach()
            intake = TemplateIntakeGuide()
            label = "template"
    return Engine(
        DivinationPlaybook(), reader=reader, coach=coach, intake=intake
    ), label


def play_enabled() -> bool:
    return os.getenv("YAE_WEB_PLAY", "").strip().lower() in {"1", "true", "yes"}


def prefer_llm_from_env() -> bool:
    """仪式改写/解读是否优先走 LLM。

    - ``YAE_PLAY_TEMPLATE=1``：强制模板（测试/离线）
    - ``YAE_PLAY_LLM=1``：即使 ``YAE_WEB_FAKE=1`` 也尝试 LLM
    - 默认：非 fake 时尝试 LLM（失败由 build_play_engine 回落模板）
    """
    if os.getenv("YAE_PLAY_TEMPLATE", "").strip().lower() in {"1", "true", "yes"}:
        return False
    if os.getenv("YAE_PLAY_LLM", "").strip().lower() in {"1", "true", "yes"}:
        return True
    use_fake = os.getenv("YAE_WEB_FAKE", "").strip().lower() in {"1", "true", "yes"}
    return not use_fake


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
    cards = turn.context.get("cards") or []
    if cards:
        events.append(
            {
                "type": "play.cards",
                "generation": generation,
                "cards": cards,
            }
        )
    reading = turn.context.get("reading")
    if reading:
        events.append(
            {
                "type": "play.reading",
                "generation": generation,
                "reading": reading,
            }
        )
    violates = [m.name for m in turn.metrics if m.kind == "violate"]
    if violates:
        events.append(
            {
                "type": "play.hint",
                "generation": generation,
                "hint": violates[-1],
            }
        )
    text = "\n".join(line for line in turn.assistant_texts if line).strip()
    if text:
        events.append(
            {"type": "text.delta", "generation": generation, "delta": text}
        )
    return events


def turn_to_json(
    turn: TurnResult, *, generation: int, reader: str = ""
) -> dict[str, Any]:
    """仪式页用的一次性 JSON（非 SSE）。"""
    slots = turn.slots
    display_question = (
        (slots.get("raw_question") or "").strip()
        or (slots.get("seed") or "").strip()
        or (slots.get("want") or "").strip()
        or (slots.get("question") or "").strip()
    )
    return {
        "generation": generation,
        "stage": turn.stage.value,
        "slots": slots,
        "display_question": display_question,
        "intake_probes": int(turn.context.get("intake_probes") or 0),
        "cards": list(turn.context.get("cards") or []),
        "proposed_question": turn.context.get("proposed_question") or "",
        "propose_reason": turn.context.get("propose_reason") or "",
        "reading": turn.context.get("reading"),
        "assistant_texts": list(turn.assistant_texts),
        "done": turn.done,
        "reader": reader,
        "hints": [m.name for m in turn.metrics if m.kind == "violate"],
        "metrics": [
            {"kind": m.kind, "stage": m.stage, "name": m.name, "ok": m.ok}
            for m in turn.metrics
        ],
    }


async def _advance_through_draw(engine: Engine, turn: TurnResult) -> TurnResult:
    """提交问题或换问后：若已在抽牌位则自动翻牌进入解读。"""
    if engine.stage is Stage.DRAW and not (engine.context.get("cards") or []):
        return await engine.handle_user("抽牌")
    return turn


async def apply_play_action(
    engine: Engine,
    *,
    action: str,
    text: str = "",
) -> TurnResult:
    """把仪式页按钮映射到编排核。"""
    action = (action or "").strip().lower()
    user = (text or "").strip()

    if action == "start":
        if engine._started:
            return await engine.handle_user("")
        return await engine.start()

    if action == "submit_question":
        if not user:
            return await engine.handle_user("")
        turn = await engine.handle_user(user)
        return await _advance_through_draw(engine, turn)

    if action == "draw":
        return await engine.handle_user("抽牌")

    if action == "continue":
        return await engine.handle_user("继续")

    if action == "end":
        return await engine.handle_user("结束")

    if action in {"ask_again", "text"}:
        if not user and action == "ask_again":
            return await engine.handle_user("")
        turn = await engine.handle_user(user)
        # 收束换问会先回到 gather；把同一句再喂进采集
        if engine.stage is Stage.GATHER and user and not (
            (engine.slots.get("seed") or "").strip()
        ):
            turn = await engine.handle_user(user)
        return await _advance_through_draw(engine, turn)

    raise ValueError(f"未知动作: {action}")