"""占卜 playbook：采集 → 确认问题 → 抽卡 → 解读 → 收束。"""

from __future__ import annotations

from typing import Any

from play.engine import PlaybookDecision
from play.types import Stage, ToolCall

_DRAW_WORDS = ("抽", "开始", "翻牌", "来吧", "好了", "可以了", "就绪")
_END_WORDS = ("结束", "拜拜", "再见", "下次", "够了")
_ACCEPT_WORDS = ("确认", "好的", "可以", "就用", "用这句", "接受", "嗯")
_ORIGINAL_WORDS = ("原话", "原文", "不要改", "用我的")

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
                "把今天想问的事用一句话说清楚；我会先帮你收成更适合抽牌的问法，再请你确认。",
            ]
        if stage is Stage.CONFIRM:
            proposed = context.get("proposed_question") or slots.get("raw_question", "")
            reason = context.get("propose_reason") or ""
            return [
                f"改写提案：「{proposed}」。{reason}点「用改写」确认，或「用原话」，也可再改一句。",
            ]
        if stage is Stage.DRAW:
            question = slots.get("question", "")
            return [
                f"好，我们围绕「{question}」抽三张。准备好了就点「抽三张」。",
            ]
        if stage is Stage.INTERPRET:
            return []
        if stage is Stage.CLOSE:
            reading = context.get("reading") or {}
            step = reading.get("one_step") if isinstance(reading, dict) else ""
            if step:
                return [
                    f"可带走的一步：{step}",
                    "可以「结束本场」，或输入新问题再问一次。",
                ]
            return [
                "这一签先收到这里。可以「结束本场」，或输入新问题再问一次。",
            ]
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
        if stage is Stage.CONFIRM:
            return self._confirm(user_text, slots, context)
        if stage is Stage.DRAW:
            return self._draw(user_text, slots, context)
        if stage is Stage.INTERPRET:
            return self._interpret(user_text)
        if stage is Stage.CLOSE:
            return self._close(user_text)
        return PlaybookDecision(assistant_texts=["这一局已经结束了。"])

    def _gather(self, user_text: str, slots: dict[str, str]) -> PlaybookDecision:
        if not user_text:
            return PlaybookDecision(
                assistant_texts=["我在听。用一句话告诉我你想问什么。"],
            )
        if _looks_like_chitchat(user_text) and "raw_question" not in slots:
            return PlaybookDecision(
                assistant_texts=[
                    "可以先寒暄，不过抽牌前我需要你的问题。今天最想问的是哪一件？",
                ],
                violate="gather_without_question",
            )
        return PlaybookDecision(
            assistant_texts=["收到，我先帮你收一收问法。"],
            slot_updates={"raw_question": user_text},
            next_stage=Stage.CONFIRM,
        )

    def _confirm(
        self,
        user_text: str,
        slots: dict[str, str],
        context: dict[str, Any],
    ) -> PlaybookDecision:
        raw = slots.get("raw_question", "")
        proposed = context.get("proposed_question") or raw
        if _wants_original(user_text):
            question = raw or proposed
            return PlaybookDecision(
                assistant_texts=["好，就用你的原话。"],
                slot_updates={"question": question},
                next_stage=Stage.DRAW,
            )
        if _wants_accept(user_text) or not user_text:
            question = proposed or raw
            return PlaybookDecision(
                assistant_texts=["好，就用这句。"],
                slot_updates={"question": question},
                next_stage=Stage.DRAW,
            )
        # 用户另写一句：直接作为最终问题
        return PlaybookDecision(
            assistant_texts=["好，按你刚改的这句来。"],
            slot_updates={"question": user_text},
            next_stage=Stage.DRAW,
        )

    def _draw(
        self,
        user_text: str,
        slots: dict[str, str],
        context: dict[str, Any],
    ) -> PlaybookDecision:
        if "question" not in slots:
            return PlaybookDecision(
                assistant_texts=["还没有确认问题，先回到采集。"],
                next_stage=Stage.GATHER,
                violate="draw_without_question",
            )
        if context.get("cards"):
            return PlaybookDecision(
                assistant_texts=["牌已经在桌上了，我们直接看。"],
                next_stage=Stage.INTERPRET,
            )
        if user_text and not _wants_draw(user_text):
            return PlaybookDecision(
                assistant_texts=[
                    "抽牌前我先不解读。准备好了就点「抽三张」。",
                ],
                violate="interpret_before_draw",
            )
        return PlaybookDecision(
            assistant_texts=["好，三张牌出来了。"],
            tool_calls=[ToolCall(name="draw_cards", arguments={"n": 3})],
            next_stage=Stage.INTERPRET,
        )

    def _interpret(self, user_text: str) -> PlaybookDecision:
        _ = user_text
        return PlaybookDecision(next_stage=Stage.CLOSE)

    def _close(self, user_text: str) -> PlaybookDecision:
        if _wants_end(user_text) or not user_text:
            return PlaybookDecision(
                assistant_texts=["愿你把有用的那一步带走。我们下局见。"],
                next_stage=Stage.DONE,
            )
        return PlaybookDecision(
            assistant_texts=["好，我们换一个问题。"],
            slot_updates={"raw_question": user_text, "question": ""},
            context_updates={
                "cards": [],
                "reading": None,
                "proposed_question": "",
                "propose_reason": "",
            },
            next_stage=Stage.CONFIRM,
        )


def _wants_draw(text: str) -> bool:
    return any(word in text for word in _DRAW_WORDS)


def _wants_end(text: str) -> bool:
    return any(word in text for word in _END_WORDS)


def _wants_accept(text: str) -> bool:
    return any(word in text for word in _ACCEPT_WORDS)


def _wants_original(text: str) -> bool:
    return any(word in text for word in _ORIGINAL_WORDS)


def _looks_like_chitchat(text: str) -> bool:
    greetings = ("你好", "在吗", "嗨", "hello", "hi", "天气")
    lower = text.lower()
    if len(text) <= 4 and any(g in lower for g in greetings):
        return True
    return any(g == text.strip() for g in ("你好", "在吗", "嗨"))
