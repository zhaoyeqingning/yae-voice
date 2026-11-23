"""占卜 playbook：采集 →（静默改写）→ 抽卡 → 解读 → 收束。

用户只见原话；改写写入 question 槽供模型解读，不设「用改写/用原话」选择。
"""

from __future__ import annotations

from typing import Any

from play.engine import PlaybookDecision
from play.types import Stage, ToolCall


_DRAW_WORDS = ("抽", "开始", "翻牌", "来吧", "好了", "可以了", "就绪")
_END_WORDS = ("结束", "拜拜", "再见", "下次", "够了")

DISCLAIMER = (
    "开始前说明：这是自我觉察与决策参考，不是医疗、法律或财务建议，也不作宿命断言。"
)


class DivinationPlaybook:
    name = "divination"

    def initial_stage(self) -> Stage:
        return Stage.GATHER

    def on_enter(self, stage: Stage, slots: dict[str, str], context: dict[str, Any]) -> list[str]:
        if stage is Stage.GATHER:
            return [
                DISCLAIMER,
                "用一句话说清今天想问的事。",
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
            return self._gather(user_text, slots)
        if stage is Stage.DRAW:
            return self._draw(user_text, slots, context)
        if stage is Stage.INTERPRET:
            return self._interpret(user_text)
        if stage is Stage.CLOSE:
            return self._close(user_text)
        # CONFIRM 已废弃；若误入则收口到抽牌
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

    def _gather(self, user_text: str, slots: dict[str, str]) -> PlaybookDecision:
        if not user_text:
            return PlaybookDecision(
                assistant_texts=["我在听。用一句话告诉我你想问什么。"],
            )
        if _looks_like_chitchat(user_text) and "raw_question" not in slots:
            return PlaybookDecision(
                assistant_texts=["抽牌前我需要你的问题。今天最想问的是哪一件？"],
                violate="gather_without_question",
            )
        return PlaybookDecision(
            slot_updates={"raw_question": user_text},
            next_stage=Stage.DRAW,
        )

    def _draw(
        self,
        user_text: str,
        slots: dict[str, str],
        context: dict[str, Any],
    ) -> PlaybookDecision:
        if "question" not in slots and "raw_question" not in slots:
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
        return PlaybookDecision(
            slot_updates={"raw_question": user_text, "question": ""},
            context_updates={
                "cards": [],
                "reading": None,
                "proposed_question": "",
                "propose_reason": "",
            },
            next_stage=Stage.DRAW,
        )


def _wants_draw(text: str) -> bool:
    return any(word in text for word in _DRAW_WORDS)


def _wants_end(text: str) -> bool:
    return any(word in text for word in _END_WORDS)


def _looks_like_chitchat(text: str) -> bool:
    greetings = ("你好", "在吗", "嗨", "hello", "hi", "天气")
    lower = text.lower()
    if len(text) <= 4 and any(g in lower for g in greetings):
        return True
    return any(g == text.strip() for g in ("你好", "在吗", "嗨"))
