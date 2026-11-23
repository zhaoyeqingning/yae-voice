import asyncio

from play.engine import Engine
from play.intake import (
    INTAKE_SYSTEM,
    LlmIntakeGuide,
    parse_intake_protocol,
)
from play.playbooks import DivinationPlaybook
from play.types import Stage


class ScriptedLlm:
    """按调用次序返回不同协议文本。"""

    def __init__(self, replies: list[str]) -> None:
        self.replies = list(replies)
        self.calls = 0
        self.seen_system: str | None = None

    async def stream(
        self,
        history: list[dict[str, str]],
        user_text: str,
        *,
        system_prompt: str = "",
        user_audio: bytes | None = None,
        audio_sample_rate: int = 16000,
    ):
        _ = history, user_text, user_audio, audio_sample_rate
        self.seen_system = system_prompt
        text = self.replies[min(self.calls, len(self.replies) - 1)]
        self.calls += 1
        for char in text:
            yield char


def test_parse_intake_protocol():
    blob = (
        "READY: no\n"
        "DOMAIN: 工作\n"
        "SITUATION: -\n"
        "WANT: -\n"
        "CONSTRAINT: -\n"
        "SAY: 目前卡在哪一步？\n"
    )
    parsed = parse_intake_protocol(blob)
    assert parsed["READY"] == "no"
    assert parsed["DOMAIN"] == "工作"
    assert "卡在" in parsed["SAY"]


def test_llm_intake_multi_turn_then_draw():
    async def scenario() -> None:
        llm = ScriptedLlm(
            [
                (
                    "READY: no\n"
                    "DOMAIN: 工作\n"
                    "SITUATION: -\n"
                    "WANT: -\n"
                    "CONSTRAINT: -\n"
                    "SAY: 目前卡在哪一步？\n"
                ),
                (
                    "READY: no\n"
                    "DOMAIN: 工作\n"
                    "SITUATION: 犹豫跳槽下月答复\n"
                    "WANT: -\n"
                    "CONSTRAINT: -\n"
                    "SAY: 你最想弄清的是哪一点？\n"
                ),
                (
                    "READY: yes\n"
                    "DOMAIN: 工作\n"
                    "SITUATION: 犹豫跳槽下月答复\n"
                    "WANT: 留下与离开各要面对什么\n"
                    "CONSTRAINT: -\n"
                    "SAY: -\n"
                ),
            ]
        )
        engine = Engine(
            DivinationPlaybook(),
            intake=LlmIntakeGuide(llm),
        )
        await engine.start()

        t1 = await engine.handle_user("最近很烦")
        assert t1.stage is Stage.GATHER
        assert "卡在" in (t1.assistant_texts[0] if t1.assistant_texts else "")
        assert t1.slots.get("domain") == "工作"
        assert llm.seen_system == INTAKE_SYSTEM
        assert int(t1.context.get("intake_probes") or 0) == 1

        t2 = await engine.handle_user("犹豫跳槽，下月要答复")
        assert t2.stage is Stage.GATHER
        assert t2.slots.get("situation")

        t3 = await engine.handle_user("留下与离开各要面对什么")
        assert t3.stage is Stage.DRAW
        assert t3.slots.get("raw_question")
        assert t3.slots.get("question")  # 静默改写
        assert llm.calls == 3

    asyncio.run(scenario())


def test_llm_intake_falls_back_when_unstructured():
    async def scenario() -> None:
        llm = ScriptedLlm(["随便聊聊天气吧。"])
        guide = LlmIntakeGuide(llm)
        turn = await guide.turn(
            "我该不该换工作？",
            {},
            probes_used=0,
            history=[],
        )
        # 回落模板：富问题可一次齐槽
        assert turn.ready
        assert turn.slot_updates.get("domain") == "工作"

    asyncio.run(scenario())
