"""工具注册表。洗牌在服务端，揭晓只按客户端提交的位置。"""

from __future__ import annotations

import random
from typing import Any, Callable

from play.themes import TAROT_DECK
from play.types import ToolResult

ToolFn = Callable[[dict[str, Any]], ToolResult]

# 简化牌面：足够演示「抽到什么 → 解读引用」
_DECK = list(TAROT_DECK)


def draw_cards(arguments: dict[str, Any]) -> ToolResult:
    raw_n = arguments.get("n", 3)
    try:
        n = int(raw_n)
    except (TypeError, ValueError):
        return ToolResult(name="draw_cards", ok=False, error="n 必须是整数")
    if n < 1 or n > 5:
        return ToolResult(name="draw_cards", ok=False, error="n 需在 1~5")
    rng = random.Random(arguments.get("seed"))
    picks = rng.sample(_DECK, k=n)
    cards = [
        {"position": index + 1, "name": name, "meaning": meaning}
        for index, (name, meaning) in enumerate(picks)
    ]
    return ToolResult(name="draw_cards", ok=True, output={"cards": cards})


def _deck_items(deck: list[Any]) -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    for entry in deck:
        if isinstance(entry, dict):
            name = str(entry.get("name") or "").strip()
            meaning = str(entry.get("meaning") or "").strip()
        else:
            name = str(entry[0]).strip()
            meaning = str(entry[1]).strip()
        if name:
            items.append((name, meaning))
    return items


def shuffle_spread(arguments: dict[str, Any]) -> ToolResult:
    """洗开一副背面朝上的器物。牌面留在服务端，不交给模型指定。"""
    items = _deck_items(list(arguments.get("deck") or []))
    raw_n = arguments.get("n", len(items))
    try:
        n = int(raw_n)
    except (TypeError, ValueError):
        return ToolResult(name="shuffle_spread", ok=False, error="n 必须是整数")
    if n < 1 or n > len(items):
        return ToolResult(name="shuffle_spread", ok=False, error="摊开的数量超出牌组")
    rng = random.Random(arguments.get("seed"))
    picks = rng.sample(items, k=n)
    spread = [
        {"slot": index, "name": name, "meaning": meaning}
        for index, (name, meaning) in enumerate(picks)
    ]
    return ToolResult(name="shuffle_spread", ok=True, output={"spread": spread})


def reveal_spread(arguments: dict[str, Any]) -> ToolResult:
    """按位置揭晓。位置由用户点选，名字来自已经洗好的那一副。"""
    spread = list(arguments.get("spread") or [])
    raw_positions = arguments.get("positions")
    if not isinstance(raw_positions, list) or not raw_positions:
        return ToolResult(name="reveal_spread", ok=False, error="还没有选中的位置")
    cards: list[dict[str, Any]] = []
    seen: set[int] = set()
    for index, slot in enumerate(raw_positions):
        try:
            slot_i = int(slot)
        except (TypeError, ValueError):
            return ToolResult(name="reveal_spread", ok=False, error="位置必须是整数")
        if slot_i in seen or slot_i < 0 or slot_i >= len(spread):
            return ToolResult(name="reveal_spread", ok=False, error="位置不在摊开的范围内")
        seen.add(slot_i)
        item = spread[slot_i]
        cards.append(
            {
                "position": index + 1,
                "slot": slot_i,
                "name": item.get("name"),
                "meaning": item.get("meaning"),
            }
        )
    return ToolResult(name="reveal_spread", ok=True, output={"cards": cards})


DEFAULT_TOOLS: dict[str, ToolFn] = {
    "draw_cards": draw_cards,
    "shuffle_spread": shuffle_spread,
    "reveal_spread": reveal_spread,
}


class ToolRegistry:
    def __init__(self, tools: dict[str, ToolFn] | None = None) -> None:
        self._tools = dict(tools or DEFAULT_TOOLS)

    def call(self, name: str, arguments: dict[str, Any] | None = None) -> ToolResult:
        fn = self._tools.get(name)
        if fn is None:
            return ToolResult(name=name, ok=False, error=f"未知工具: {name}")
        return fn(arguments or {})
