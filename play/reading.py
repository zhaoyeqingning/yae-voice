"""解读生成：必须吃「用户问题 + 牌面」，禁止空手上戏。"""

from __future__ import annotations

from typing import Any, Protocol

from ports import Llm

READING_SYSTEM = (
    "你是占卜仪式的解读主持。"
    "只能依据用户问题与给定牌面作简短解读；"
    "禁止编造用户没说过的个人信息；"
    "必须点名用户的问题，并点到至少一张牌名；"
    "用简体中文短句，总共不超过 120 字。"
)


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
    lines.append("请按系统要求给出解读。")
    return "\n".join(lines)


def template_reading(question: str, cards: list[dict[str, Any]]) -> str:
    prompt_ok = build_reading_prompt(question, cards)  # 同样强制校验
    _ = prompt_ok
    parts = [f"你问的是「{question.strip()}」。牌面是："]
    for card in cards:
        parts.append(
            f"第{card['position']}张「{card['name']}」——{card['meaning']}。"
        )
    parts.append(
        "合在一起看：先澄清自己要什么，再小步推进，把选择收束成一件可做的事。"
    )
    return "".join(parts)


class ReadingProvider(Protocol):
    async def compose(self, question: str, cards: list[dict[str, Any]]) -> str: ...


class TemplateReader:
    async def compose(self, question: str, cards: list[dict[str, Any]]) -> str:
        return template_reading(question, cards)


class LlmReader:
    def __init__(self, llm: Llm) -> None:
        self.llm = llm

    async def compose(self, question: str, cards: list[dict[str, Any]]) -> str:
        user_prompt = build_reading_prompt(question, cards)
        parts: list[str] = []
        async for delta in self.llm.stream(
            [],
            user_prompt,
            system_prompt=READING_SYSTEM,
        ):
            parts.append(delta)
        text = "".join(parts).strip()
        if not text:
            # 模型空回时回退模板，保证仪式不中断
            return template_reading(question, cards)
        return text
