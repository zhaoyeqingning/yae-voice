"""解读生成：必须吃「用户问题 + 牌面」，输出四段结构 + 一步行动。"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Protocol

from ports import Llm

READING_SYSTEM = (
    "你是有温度的读牌搭子，用口语化简体中文。"
    "只能依据用户问题与给定牌面；可轻轻点出牌面暗示的情绪与卡点，但禁止编造用户没说过的事实；"
    "禁止恐吓式预言、宿命断言与医疗法律结论。"
    "严格按下面四段输出，每段一行，前缀必须保留：\n"
    "总览：...\n"
    "逐牌：第1张名=...；第2张名=...；第3张名=...\n"
    "串联：...\n"
    "一步：...\n"
    "总览与串联要生活、好懂；一步必须是今天能做的一件小事。"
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
        overview=(
            f"关于「{question.strip()}」，这组牌像在轻轻敲你：先看清情绪，再往前挪一步。"
        ),
        per_card=per_card,
        synthesis=(
            f"串起来说：你在「{question.strip()}」里可能既想动又怕动；"
            "牌面更像提醒你先承认卡住的点，再收成一件今天就能做的小事。"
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
