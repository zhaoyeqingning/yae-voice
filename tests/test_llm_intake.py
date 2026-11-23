import asyncio

from play.engine import Engine
from play.intake import (
    INTAKE_SYSTEM,
    MIN_INTAKE_PROBES,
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
        "MOOD: 焦虑犹豫\n"
        "SAY: 听起来工作这事在心里转了好几圈。眼下最揪你的是哪一步？\n"
    )
    parsed = parse_intake_protocol(blob)
    assert parsed["READY"] == "no"
    assert parsed["DOMAIN"] == "工作"
    assert parsed["MOOD"] == "焦虑犹豫"
    assert "揪你" in parsed["SAY"]


def test_llm_intake_multi_turn_then_draw():
    async def scenario() -> None:
        llm = ScriptedLlm(
            [
                (
                    "READY: yes\n"
                    "DOMAIN: 工作\n"
                    "SITUATION: 最近很烦\n"
                    "WANT: 最近很烦\n"
                    "CONSTRAINT: -\n"
                    "MOOD: 烦躁\n"
                    "SAY: -\n"
                ),
                (
                    "READY: no\n"
                    "DOMAIN: 工作\n"
                    "SITUATION: 犹豫跳槽下月答复\n"
                    "WANT: -\n"
                    "CONSTRAINT: -\n"
                    "MOOD: 犹豫\n"
                    "SAY: 会不会其实怕选错又怕拖着？你最想先看清哪一点？\n"
                ),
                (
                    "READY: yes\n"
                    "DOMAIN: 工作\n"
                    "SITUATION: 犹豫跳槽下月答复\n"
                    "WANT: 留下与离开各要面对什么\n"
                    "CONSTRAINT: -\n"
                    "MOOD: 想看清\n"
                    "SAY: -\n"
                ),
            ]
        )
        engine = Engine(
            DivinationPlaybook(),
            intake=LlmIntakeGuide(llm),
        )
        await engine.start()

        # 首轮即使模型 READY，也被 MIN 门禁压住
        t1 = await engine.handle_user("最近很烦")
        assert t1.stage is Stage.GATHER
        assert t1.assistant_texts
        assert llm.seen_system == INTAKE_SYSTEM
        assert int(t1.context.get("intake_probes") or 0) >= 1

        t2 = await engine.handle_user("犹豫跳槽，下月要答复")
        assert t2.stage is Stage.GATHER

        t3 = await engine.handle_user("留下与离开各要面对什么")
        assert t3.stage is Stage.DRAW
        assert t3.slots.get("raw_question")
        assert t3.slots.get("question")
        assert int(t3.context.get("intake_probes") or 0) >= MIN_INTAKE_PROBES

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
        # 回落模板：首轮不 ready（MIN=2）
        assert not turn.ready
        assert turn.slot_updates.get("domain") == "工作"

    asyncio.run(scenario())
