"""解读生成：必须吃「用户问题 + 牌面」，输出四段结构 + 一步行动。"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Protocol

from ports import Llm

READING_SYSTEM = (
    "你是占卜仪式的解读主持。"
    "只能依据用户问题与给定牌面解读；禁止编造用户没说过的信息；"
    "禁止恐吓式预言与医疗法律结论。"
    "严格按下面四段输出，每段一行，前缀必须保留：\n"
    "总览：...\n"
    "逐牌：第1张名=...；第2张名=...；第3张名=...\n"
    "串联：...\n"
    "一步：...\n"
    "一步必须是今天能做的一件小事。全文简体中文。"
)


@dataclass
class ReadingParts:
    overview: str
    per_card: list[str]
    synthesis: str
    one_step: str

    def as_text(self) -> str:
        lines = [f"总览：{self.overview}"]
        if self.per_card:
            lines.append("逐牌：" + "；".join(self.per_card))
        lines.append(f"串联：{self.synthesis}")
        lines.append(f"一步：{self.one_step}")
        return "\n".join(lines)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_reading_prompt(question: str, cards: list[dict[str, Any]]) -> str:
    if not (question or "").strip():
        raise ValueError("解读需要用户问题")
    if not cards:
        raise ValueError("解读需要牌面")
    lines = [f"用户问题：{question.strip()}", "牌面："]
    for card in cards:
        lines.append(
            f"- 第{card.get('position')}张 {card.get('name')}（{card.get('meaning')}）"
        )
    lines.append("请按系统要求四段输出。")
    return "\n".join(lines)


def template_reading(question: str, cards: list[dict[str, Any]]) -> ReadingParts:
    _ = build_reading_prompt(question, cards)
    per_card = [
        f"第{card['position']}张「{card['name']}」={card['meaning']}"
        for card in cards
    ]
    return ReadingParts(
        overview=f"围绕「{question.strip()}」，这组牌偏澄清与推进。",
        per_card=per_card,
        synthesis=(
            f"合在一起看：先承认你在「{question.strip()}」里真正卡住的点，"
            "再把选择收成一件可做的事。"
        ),
        one_step="今天写下你最怕失去与最想得到的各一件，只写三分钟。",
    )


def parse_reading_text(text: str, cards: list[dict[str, Any]]) -> ReadingParts | None:
    """尽力解析模型四段输出；失败返回 None。"""
    overview = ""
    synthesis = ""
    one_step = ""
    per_card: list[str] = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if line.startswith("总览："):
            overview = line[3:].strip()
        elif line.startswith("逐牌："):
            body = line[3:].strip()
            per_card = [p.strip() for p in body.split("；") if p.strip()]
        elif line.startswith("串联："):
            synthesis = line[3:].strip()
        elif line.startswith("一步："):
            one_step = line[3:].strip()
    if not (overview and synthesis and one_step):
        return None
    if not per_card:
        per_card = [f"第{c['position']}张「{c['name']}」" for c in cards]
    return ReadingParts(
        overview=overview,
        per_card=per_card,
        synthesis=synthesis,
        one_step=one_step,
    )


class ReadingProvider(Protocol):
    async def compose(
        self, question: str, cards: list[dict[str, Any]]
    ) -> ReadingParts: ...


class TemplateReader:
    async def compose(
        self, question: str, cards: list[dict[str, Any]]
    ) -> ReadingParts:
        return template_reading(question, cards)


class LlmReader:
    def __init__(self, llm: Llm) -> None:
        self.llm = llm

    async def compose(
        self, question: str, cards: list[dict[str, Any]]
    ) -> ReadingParts:
        user_prompt = build_reading_prompt(question, cards)
        parts: list[str] = []
        async for delta in self.llm.stream(
            [],
            user_prompt,
            system_prompt=READING_SYSTEM,
        ):
            parts.append(delta)
        text = "".join(parts).strip()
        parsed = parse_reading_text(text, cards) if text else None
        if parsed is None:
            return template_reading(question, cards)
        joined = parsed.as_text()
        # 必须点到至少一张牌名
        if not any(card.get("name") and card["name"] in joined for card in cards):
            return template_reading(question, cards)
        return parsed
