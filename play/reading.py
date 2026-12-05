"""解读生成：必须吃「用户问题 + 牌面」，输出四段结构 + 一步行动。"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Protocol

from play.voice import VOICE_RULES
from ports import Llm


def reading_system(*, count: int = 3, unit: str = "张", note: str = "") -> str:
    """按玩法件数与量词生成 system，不写死「三张牌」。"""
    n = max(1, int(count or 1))
    u = (unit or "张").strip() or "张"
    if n == 1:
        lead = f"你在给对面的人讲这一{u}，简体中文。"
        per_line = f"逐牌：第1{u}名=...\n"
    else:
        lead = f"你在给对面的人讲这{n}{u}，简体中文。"
        bits = "；".join(f"第{i}{u}名=..." for i in range(1, n + 1))
        per_line = f"逐牌：{bits}\n"
    extra = (note or "").strip()
    return (
        lead
        + VOICE_RULES
        + "只根据对方的问题和牌面讲。可以点一下可能的心情，不编造没说过的事。"
        "不恐吓，不说命定，不下医疗法律结论。"
        "采集槽只作背景，不要把「领域在…现状是…」这类话写进给用户看的句子。"
        "四段各一行，前缀必须留着：\n"
        "总览：...\n"
        + per_line
        + "串联：...\n"
        "一步：...\n"
        "一步是今天能做的一件小事。总览和串联别写成小结报告。"
        + (f"补充：{extra}" if extra else "")
    )


# 兼容旧测例：默认三张塔罗。
READING_SYSTEM = reading_system(count=3, unit="张")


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


def _slot_bits(slots: dict[str, str] | None) -> list[str]:
    if not slots:
        return []
    domain = (slots.get("domain") or "").strip()
    situation = (slots.get("situation") or "").strip()
    want = (slots.get("want") or "").strip()
    bits: list[str] = []
    if domain:
        bits.append(f"领域在{domain}")
    if situation:
        bits.append(f"现状是{situation}")
    if want:
        bits.append(f"想看清{want}")
    return bits


def build_reading_prompt(
    question: str,
    cards: list[dict[str, Any]],
    slots: dict[str, str] | None = None,
    *,
    note: str = "",
    unit: str = "张",
) -> str:
    if not (question or "").strip():
        raise ValueError("解读需要用户问题")
    if not cards:
        raise ValueError("解读需要牌面")
    lines = [f"用户问题：{question.strip()}"]
    bits = _slot_bits(slots)
    if bits:
        lines.append("采集到的信息（仅供你参考，不要原样念给对方）：" + "；".join(bits))
    lines.append("牌面：")
    for card in cards:
        lines.append(
            f"- 第{card.get('position')}{unit} {card.get('name')}（{card.get('meaning')}）"
        )
    if note:
        lines.append(note)
    lines.append("请按系统要求四段输出。")
    return "\n".join(lines)


def template_reading(
    question: str,
    cards: list[dict[str, Any]],
    slots: dict[str, str] | None = None,
    *,
    note: str = "",
    one_step: str = "",
    unit: str = "张",
) -> ReadingParts:
    """槽位只进 prompt；上屏逐条用牌义 + 对问题的一句落点。"""
    _ = build_reading_prompt(question, cards, slots, note=note, unit=unit)
    focus = question.strip()
    # 用 want/situation 轻轻落点，但不拼「领域在…」问卷腔
    anchor = ""
    if slots:
        want = (slots.get("want") or "").strip()
        situation = (slots.get("situation") or "").strip()
        if want and want != focus:
            anchor = want
        elif situation and situation != focus:
            anchor = situation
    _TAILS = (
        "先停在这一角。",
        "先摸清这一头。",
        "先承认这一侧。",
    )
    per_card: list[str] = []
    for i, card in enumerate(cards):
        meaning = (card.get("meaning") or "").strip()
        name = card.get("name") or "—"
        pos = card.get("position")
        tail = _TAILS[i % len(_TAILS)]
        if anchor:
            line = f"第{pos}{unit}「{name}」：{meaning}。放到「{anchor}」上，{tail}"
        else:
            line = f"第{pos}{unit}「{name}」：{meaning}。围着这件事，{tail}"
        per_card.append(line)
    if len(cards) == 1:
        overview = f"围着「{focus}」看，这一{unit}先照见眼前，也提醒别硬冲。"
    else:
        overview = f"围着「{focus}」看，这{len(cards)}{unit}偏往前走，也提醒别硬冲。"
    return ReadingParts(
        overview=overview,
        per_card=per_card,
        synthesis=f"放到「{focus}」上，先承认卡在哪，再收成一件今天能做的事。",
        one_step=one_step.strip()
        or "今天写下你最怕失去与最想得到的各一件，只写三分钟。",
    )


def parse_reading_text(
    text: str, cards: list[dict[str, Any]], *, unit: str = "张"
) -> ReadingParts | None:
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
        per_card = [f"第{c['position']}{unit}「{c['name']}」" for c in cards]
    return ReadingParts(
        overview=overview,
        per_card=per_card,
        synthesis=synthesis,
        one_step=one_step,
    )


class ReadingProvider(Protocol):
    async def compose(
        self,
        question: str,
        cards: list[dict[str, Any]],
        slots: dict[str, str] | None = None,
        *,
        note: str = "",
        one_step: str = "",
        unit: str = "张",
    ) -> ReadingParts: ...


class TemplateReader:
    async def compose(
        self,
        question: str,
        cards: list[dict[str, Any]],
        slots: dict[str, str] | None = None,
        *,
        note: str = "",
        one_step: str = "",
        unit: str = "张",
    ) -> ReadingParts:
        return template_reading(
            question, cards, slots, note=note, one_step=one_step, unit=unit
        )


class LlmReader:
    def __init__(self, llm: Llm) -> None:
        self.llm = llm

    async def compose(
        self,
        question: str,
        cards: list[dict[str, Any]],
        slots: dict[str, str] | None = None,
        *,
        note: str = "",
        one_step: str = "",
        unit: str = "张",
    ) -> ReadingParts:
        user_prompt = build_reading_prompt(
            question, cards, slots, note=note, unit=unit
        )
        system = reading_system(count=len(cards), unit=unit, note=note)
        parts: list[str] = []
        async for delta in self.llm.stream(
            [],
            user_prompt,
            system_prompt=system,
        ):
            parts.append(delta)
        text = "".join(parts).strip()
        parsed = parse_reading_text(text, cards, unit=unit) if text else None
        if parsed is None:
            return template_reading(
                question, cards, slots, note=note, one_step=one_step, unit=unit
            )
        joined = parsed.as_text()
        # 必须点到至少一张牌名
        if not any(card.get("name") and card["name"] in joined for card in cards):
            return template_reading(
                question, cards, slots, note=note, one_step=one_step, unit=unit
            )
        return parsed
