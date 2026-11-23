"""占卜 playbook：多轮采集 →（静默改写）→ 抽卡 → 解读 → 收束。

用户只见原话/焦点句；改写写入 question 槽供模型解读。
"""

from __future__ import annotations

from typing import Any

from play.engine import PlaybookDecision
from play.intake import is_chitchat, process_intake
from play.types import Stage, ToolCall

_DRAW_WORDS = ("抽", "开始", "翻牌", "来吧", "好了", "可以了", "就绪")
_END_WORDS = ("结束", "拜拜", "再见", "下次", "够了")

DISCLAIMER = (
    "开始前说明：这是自我觉察与决策参考，不是医疗、法律或财务建议，也不作宿命断言。"
)

_INTAKE_SLOT_KEYS = ("seed", "domain", "situation", "want", "constraint", "raw_question", "question")


class DivinationPlaybook:
    name = "divination"

    def initial_stage(self) -> Stage:
        return Stage.GATHER

    def on_enter(self, stage: Stage, slots: dict[str, str], context: dict[str, Any]) -> list[str]:
        if stage is Stage.GATHER:
            return [
                DISCLAIMER,
                "先用一句话说今天想问的事；我会再问一两句把焦点收清楚。",
            ]
        if stage is Stage.DRAW:
            return []
        if stage is Stage.INTERPRET:
            return []
        if stage is Stage.CLOSE:
            reading = context.get("reading") or {}
            step = reading.get("one_step") if isinstance(reading, dict) else ""
            if step:
                return [f"可带走的一步：{step}"]
            return ["这一签先收到这里。"]
        return []

    def handle(
        self,
        stage: Stage,
        user_text: str,
        slots: dict[str, str],
        context: dict[str, Any],
    ) -> PlaybookDecision:
        if stage is Stage.GATHER:
            return self._gather(user_text, slots, context)
        if stage is Stage.DRAW:
            return self._draw(user_text, slots, context)
        if stage is Stage.INTERPRET:
            return self._interpret(user_text)
        if stage is Stage.CLOSE:
            return self._close(user_text)
        if stage is Stage.CONFIRM:
            question = (
                context.get("proposed_question")
                or slots.get("question")
                or slots.get("raw_question", "")
            )
            return PlaybookDecision(
                slot_updates={"question": question},
                next_stage=Stage.DRAW,
            )
        return PlaybookDecision(assistant_texts=["这一局已经结束了。"])

    def _gather(
        self,
        user_text: str,
        slots: dict[str, str],
        context: dict[str, Any],
    ) -> PlaybookDecision:
        if is_chitchat(user_text, slots):
            return PlaybookDecision(
                assistant_texts=["抽牌前我需要你的问题。今天最想问的是哪一件？"],
                violate="gather_without_question",
            )
        probes = int(context.get("intake_probes") or 0)
        turn = process_intake(user_text, slots, probes_used=probes)
        ctx: dict[str, Any] = {}
        if turn.probes_delta:
            ctx["intake_probes"] = probes + turn.probes_delta
        if turn.ready:
            return PlaybookDecision(
                assistant_texts=[],
                slot_updates=turn.slot_updates,
                context_updates=ctx,
                next_stage=Stage.DRAW,
                violate=turn.violate,
            )
        texts = [turn.assistant_text] if turn.assistant_text else []
        return PlaybookDecision(
            assistant_texts=texts,
            slot_updates=turn.slot_updates,
            context_updates=ctx,
            violate=turn.violate,
        )

    def _draw(
        self,
        user_text: str,
        slots: dict[str, str],
        context: dict[str, Any],
    ) -> PlaybookDecision:
        if not (
            (slots.get("question") or "").strip()
            or (slots.get("raw_question") or "").strip()
            or (slots.get("seed") or "").strip()
        ):
            return PlaybookDecision(
                assistant_texts=["还没有问题，先回到采集。"],
                next_stage=Stage.GATHER,
                violate="draw_without_question",
            )
        if context.get("cards"):
            return PlaybookDecision(next_stage=Stage.INTERPRET)
        if user_text and not _wants_draw(user_text):
            return PlaybookDecision(
                assistant_texts=["牌阵还未打开。"],
                violate="interpret_before_draw",
            )
        return PlaybookDecision(
            tool_calls=[ToolCall(name="draw_cards", arguments={"n": 3})],
            next_stage=Stage.INTERPRET,
        )

    def _interpret(self, user_text: str) -> PlaybookDecision:
        _ = user_text
        return PlaybookDecision(next_stage=Stage.CLOSE)

    def _close(self, user_text: str) -> PlaybookDecision:
        if _wants_end(user_text) or not user_text:
            return PlaybookDecision(
                assistant_texts=["愿你把有用的那一步带走。"],
                next_stage=Stage.DONE,
            )
        cleared = {key: "" for key in _INTAKE_SLOT_KEYS}
        return PlaybookDecision(
            slot_updates=cleared,
            context_updates={
                "cards": [],
                "reading": None,
                "proposed_question": "",
                "propose_reason": "",
                "intake_probes": 0,
            },
            next_stage=Stage.GATHER,
        )


def _wants_draw(text: str) -> bool:
    return any(word in text for word in _DRAW_WORDS)


def _wants_end(text: str) -> bool:
    return any(word in text for word in _END_WORDS)
