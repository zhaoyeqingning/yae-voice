"""提问教练：把原话改成更适合占卜的开放式问题；须经用户确认。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

from play.voice import VOICE_RULES
from ports import Llm

COACH_SYSTEM = (
    "把原话收成一句能拿去抽牌的问法，简体中文，像随口说的。"
    + VOICE_RULES
    + "落在对方自己能看见或能做的一侧。不做是非审判，不窥探别人隐私，不下医疗法律结论。"
    "只输出两行：第一行问题；第二行不超过20字的理由。不要编号。"
)


@dataclass(frozen=True)
class QuestionProposal:
    original: str
    proposed: str
    reason: str


class QuestionCoach(Protocol):
    async def propose(self, raw: str) -> QuestionProposal: ...


class TemplateCoach:
    """无模型时的规则改写，保证仪式可离线跑通。"""

    async def propose(self, raw: str) -> QuestionProposal:
        text = (raw or "").strip()
        if not text:
            raise ValueError("改写需要用户原话")
        proposed = text
        reason = "保持你的原意，稍作开放。"
        closed = bool(
            re.search(r"(吗|么|吧|？|\?)\s*$", text)
            or re.search(r"(该不该|能不能|会不会|是不是)", text)
        )
        if closed:
            core = re.sub(r"^(我)?(该不该|能不能|会不会|是不是)", "", text)
            core = re.sub(r"[吗么吧？\?]+$", "", core).strip(" ，,")
            if "换工作" in text or "工作" in text:
                proposed = "面对这份工作选择，我真正需要想清楚的是什么？"
            elif "爱" in text or "喜欢" in text:
                proposed = "在这段关系里，我需要看见和面对的是什么？"
            else:
                proposed = f"关于「{core or text}」，我需要理解或准备的是什么？"
            reason = "从是非题改成可探索的开放问法。"
        if re.search(r"(他|她|他们|对方).*(想|爱|恨|会)", text):
            proposed = "在这段关系里，我能做的选择和需要守的边界是什么？"
            reason = "把焦点从猜测他人转回你自己。"
        return QuestionProposal(original=text, proposed=proposed, reason=reason)


class LlmCoach:
    def __init__(self, llm: Llm) -> None:
        self.llm = llm
        self._fallback = TemplateCoach()

    async def propose(self, raw: str) -> QuestionProposal:
        text = (raw or "").strip()
        if not text:
            raise ValueError("改写需要用户原话")
        parts: list[str] = []
        async for delta in self.llm.stream(
            [],
            f"用户原话：{text}",
            system_prompt=COACH_SYSTEM,
        ):
            parts.append(delta)
        blob = "".join(parts).strip()
        lines = [ln.strip() for ln in blob.splitlines() if ln.strip()]
        if not lines:
            return await self._fallback.propose(text)
        proposed = lines[0].strip("「」\"'")
        reason = lines[1] if len(lines) > 1 else "已收成更适合抽牌的问法。"
        if len(proposed) < 4:
            return await self._fallback.propose(text)
        return QuestionProposal(original=text, proposed=proposed, reason=reason)
