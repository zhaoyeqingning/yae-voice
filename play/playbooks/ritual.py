"""同一套阶段机上的仪式玩法。塔罗、求签、梦境只换主题。"""

from __future__ import annotations

from typing import Any

from play.engine import PlaybookDecision
from play.themes import RitualTheme, theme_for
from play.types import Stage, ToolCall

_DRAW_WORDS = ("抽", "开始", "翻牌", "来吧", "好了", "可以了", "就绪")
_END_WORDS = ("结束", "拜拜", "再见", "下次", "够了")

_INTAKE_SLOT_KEYS = (
    "seed",
    "domain",
    "situation",
    "want",
    "constraint",
    "raw_question",
    "question",
)


class RitualPlaybook:
    def __init__(self, theme: RitualTheme) -> None:
        self.theme = theme
        self.name = theme.playbook_name

    def initial_stage(self) -> Stage:
        return Stage.GATHER

    def on_enter(self, stage: Stage, slots: dict[str, str], context: dict[str, Any]) -> list[str]:
        _ = slots, context
        if stage is Stage.GATHER:
            return [self.theme.disclaimer, self.theme.opening]
        if stage is Stage.DRAW:
            return [self.theme.draw_invite]
        return []

    def handle(
        self,
        stage: Stage,
        user_text: str,
        slots: dict[str, str],
        context: dict[str, Any],
    ) -> PlaybookDecision:
        if stage is Stage.GATHER:
            return PlaybookDecision(assistant_texts=[self.theme.opening])
        if stage is Stage.DRAW:
            return self._draw(user_text, slots, context)
        if stage is Stage.INTERPRET:
            return PlaybookDecision(next_stage=Stage.CLOSE)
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

        spread = list(context.get("spread") or [])
        pick_count = int(context.get("pick_count") or self.theme.pick_count)
        explicit = _parse_pick(user_text)
        if explicit is not None:
            if not _valid_positions(explicit, len(spread), pick_count):
                return PlaybookDecision(
                    assistant_texts=[self.theme.bad_pick],
                    violate="bad_pick",
                )
            positions = explicit
        elif user_text and not _wants_draw(user_text):
            return PlaybookDecision(
                assistant_texts=[self.theme.not_yet],
                violate="interpret_before_draw",
            )
        else:
            positions = list(range(min(pick_count, len(spread))))

        return PlaybookDecision(
            tool_calls=[ToolCall(name="reveal_spread", arguments={"positions": positions})],
            next_stage=Stage.INTERPRET,
        )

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
                "spread": [],
                "reading": None,
                "proposed_question": "",
                "propose_reason": "",
                "intake_probes": 0,
                "intake_history": [],
            },
            next_stage=Stage.GATHER,
        )


def playbook_for(play: str) -> RitualPlaybook:
    return RitualPlaybook(theme_for(play))


def _parse_pick(text: str) -> list[int] | None:
    raw = (text or "").strip()
    if not raw.startswith("pick:"):
        return None
    body = raw[5:]
    if not body.strip():
        return []
    positions: list[int] = []
    for part in body.split(","):
        piece = part.strip()
        if not piece:
            continue
        try:
            positions.append(int(piece))
        except ValueError:
            return []
    return positions


def _valid_positions(positions: list[int], spread_len: int, pick_count: int) -> bool:
    if len(positions) != pick_count or spread_len <= 0:
        return False
    if len(set(positions)) != len(positions):
        return False
    return all(0 <= item < spread_len for item in positions)


def _wants_draw(text: str) -> bool:
    return any(word in text for word in _DRAW_WORDS)


def _wants_end(text: str) -> bool:
    return any(word in text for word in _END_WORDS)
