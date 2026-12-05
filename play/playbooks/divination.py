"""塔罗玩法：RitualPlaybook 的默认主题。"""

from __future__ import annotations

from play.playbooks.ritual import RitualPlaybook
from play.themes import TAROT

DISCLAIMER = TAROT.disclaimer


class DivinationPlaybook(RitualPlaybook):
    def __init__(self) -> None:
        super().__init__(TAROT)
