"""工具注册表。阶段 A 先提供假抽卡。"""

from __future__ import annotations

import random
from typing import Any, Callable

from play.types import ToolResult

ToolFn = Callable[[dict[str, Any]], ToolResult]

# 简化牌面：足够演示「抽到什么 → 解读引用」
_DECK = [
    ("愚者", "起程与未知"),
    ("魔术师", "意愿化为行动"),
    ("女祭司", "内在与直觉"),
    ("女皇", "滋养与丰盛"),
    ("皇帝", "秩序与边界"),
    ("恋人", "选择与联结"),
    ("战车", "推进与意志"),
    ("力量", "温柔的勇气"),
    ("隐者", "独处与明灯"),
    ("命运之轮", "转机与周期"),
    ("正义", "澄清与衡量"),
    ("星星", "希望与校准"),
]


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


DEFAULT_TOOLS: dict[str, ToolFn] = {
    "draw_cards": draw_cards,
}


class ToolRegistry:
    def __init__(self, tools: dict[str, ToolFn] | None = None) -> None:
        self._tools = dict(tools or DEFAULT_TOOLS)

    def call(self, name: str, arguments: dict[str, Any] | None = None) -> ToolResult:
        fn = self._tools.get(name)
        if fn is None:
            return ToolResult(name=name, ok=False, error=f"未知工具: {name}")
        return fn(arguments or {})
