import asyncio

from play.engine import Engine
from play.playbooks import DivinationPlaybook
from play.types import Stage


def test_happy_path_reaches_done_with_tool_and_slots():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        boot = await engine.start()
        assert boot.stage is Stage.GATHER
        assert any(m.kind == "stage_enter" for m in engine.metrics)

        after_q = await engine.handle_user("我该不该换工作？")
        assert after_q.slots["question"] == "我该不该换工作？"
        assert after_q.stage is Stage.DRAW

        after_draw = await engine.handle_user("抽牌")
        assert after_draw.stage is Stage.INTERPRET
        assert len(after_draw.context.get("cards") or []) == 3
        assert any(
            m.kind == "tool_call" and m.name == "draw_cards" and m.ok
            for m in after_draw.metrics
        )
        assert any("换工作" in line for line in after_draw.assistant_texts)
        assert any(
            m.kind == "tool_call" and m.name == "compose_reading" and m.ok
            for m in engine.metrics
        )

        after_listen = await engine.handle_user("嗯")
        assert after_listen.stage is Stage.CLOSE

        done = await engine.handle_user("结束")
        assert done.stage is Stage.DONE
        assert done.done
        assert any(m.kind == "session_complete" and m.ok for m in engine.metrics)

    asyncio.run(scenario())


def test_chitchat_before_question_is_violation():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await engine.start()
        turn = await engine.handle_user("你好")
        assert turn.stage is Stage.GATHER
        assert "question" not in turn.slots
        assert any(
            m.kind == "violate" and m.name == "gather_without_question"
            for m in turn.metrics
        )

    asyncio.run(scenario())


def test_cannot_skip_draw_into_free_talk():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await engine.start()
        await engine.handle_user("最近总是失眠怎么办")
        turn = await engine.handle_user("你直接告诉我答案吧")
        assert turn.stage is Stage.DRAW
        assert not turn.context.get("cards")
        assert any(
            m.kind == "violate" and m.name == "interpret_before_draw"
            for m in turn.metrics
        )

    asyncio.run(scenario())
