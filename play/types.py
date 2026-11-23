"""编排核用到的阶段、槽位与指标事件。"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Stage(str, Enum):
    GATHER = "gather"
    CONFIRM = "confirm"
    DRAW = "draw"
    INTERPRET = "interpret"
    CLOSE = "close"
    DONE = "done"


@dataclass
class SlotSpec:
    name: str
    required: bool = True
    prompt: str = ""


@dataclass
class MetricEvent:
    kind: str  # stage_enter | stage_complete | slot_fill | tool_call | session_complete | violate
    stage: str
    name: str = ""
    ok: bool = True
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolResult:
    name: str
    ok: bool
    output: dict[str, Any] = field(default_factory=dict)
    error: str = ""
