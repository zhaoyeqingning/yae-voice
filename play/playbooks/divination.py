"""占卜 playbook：采集 → 抽卡 → 解读 → 收束。"""

from __future__ import annotations

from typing import Any

from play.engine import PlaybookDecision
from play.types import Stage, ToolCall

_DRAW_WORDS = ("抽", "开始", "翻牌", "来吧", "好了", "可以了", "就绪")
_END_WORDS = ("结束", "拜拜", "再见", "下次", "够了")


class DivinationPlaybook:
    name = "divination"

    def initial_stage(self) -> Stage:
        return Stage.GATHER

    def on_enter(self, stage: Stage, slots: dict[str, str], context: dict[str, Any]) -> list[str]:
        if stage is Stage.GATHER:
            return [
                "欢迎。把今天想问的事用一句话说清楚；说完我就带你抽牌。",
            ]
        if stage is Stage.DRAW:
            question = slots.get("question", "")
            return [
                f"好，我们围绕「{question}」抽三张。准备好了就说「抽牌」。",
            ]
        if stage is Stage.INTERPRET:
            return self._interpret_lines(slots, context)
        if stage is Stage.CLOSE:
            return [
                "这一签先收到这里。想结束就说「结束」，想再问一件事也可以直接说。",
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
        if _looks_like_chitchat(user_text) and "question" not in slots:
            return PlaybookDecision(
                assistant_texts=[
                    "可以先寒暄，不过抽牌前我需要你的问题。今天最想问的是哪一件？",
                ],
                violate="gather_without_question",
            )
        # 用户这句话当作问题（阶段 A：规则收集，不做 LLM 抽取）
        return PlaybookDecision(
            assistant_texts=["记下了。"],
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
                assistant_texts=["还没有问题，先回到采集。"],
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
                    "抽牌前我先不解读。准备好了就说「抽牌」。",
                ],
                violate="interpret_before_draw",
            )
        return PlaybookDecision(
            assistant_texts=["好，三张牌出来了。"],
            tool_calls=[ToolCall(name="draw_cards", arguments={"n": 3})],
            next_stage=Stage.INTERPRET,
        )

    def _interpret(self, user_text: str) -> PlaybookDecision:
        # 解读词在 on_enter 已给出；用户任意一句后进入收束
        _ = user_text
        return PlaybookDecision(next_stage=Stage.CLOSE)

    def _close(self, user_text: str) -> PlaybookDecision:
        if _wants_end(user_text) or not user_text:
            return PlaybookDecision(
                assistant_texts=["愿你把有用的那一句带走。我们下局见。"],
                next_stage=Stage.DONE,
            )
        # 阶段 A：再问新问题 = 新开采集（同局重置牌，保留简单）
        return PlaybookDecision(
            assistant_texts=["好，我们换一个问题。"],
            slot_updates={"question": user_text},
            context_updates={"cards": []},
            next_stage=Stage.DRAW,
        )

    def _interpret_lines(
        self, slots: dict[str, str], context: dict[str, Any]
    ) -> list[str]:
        question = slots.get("question", "")
        cards = context.get("cards") or []
        if not cards:
            return ["桌上还没有牌，我们先抽。"]
        parts = [
            f"你问的是「{question}」。",
            "牌面是：",
        ]
        for card in cards:
            parts.append(
                f"第{card['position']}张「{card['name']}」——{card['meaning']}。"
            )
        parts.append("合在一起看：先澄清自己要什么，再小步推进，把选择收束成一件可做的事。")
        return [" ".join(parts)]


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
