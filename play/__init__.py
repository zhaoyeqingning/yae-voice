"""玩法编排：状态机、槽位、工具与指标。语音外壳不在本包。"""

from play.engine import Engine, TurnResult
from play.types import MetricEvent, Stage

__all__ = ["Engine", "TurnResult", "MetricEvent", "Stage"]
