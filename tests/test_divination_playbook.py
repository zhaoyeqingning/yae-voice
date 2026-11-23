import asyncio

from play.engine import Engine
from play.playbooks import DivinationPlaybook
from play.playbooks.divination import DISCLAIMER
from play.types import Stage


def test_happy_path_reaches_done_with_tool_and_slots():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        boot = await engine.start()
        assert boot.stage is Stage.GATHER
        assert any(DISCLAIMER[:8] in line for line in boot.assistant_texts)

        after_raw = await engine.handle_user("我该不该换工作？")
        assert after_raw.stage is Stage.CONFIRM
        assert after_raw.slots["raw_question"] == "我该不该换工作？"
        assert after_raw.context.get("proposed_question")
        assert "question" not in after_raw.slots or not after_raw.slots.get("question")

        after_confirm = await engine.handle_user("确认")
        assert after_confirm.stage is Stage.DRAW
        assert after_confirm.slots["question"]

        after_draw = await engine.handle_user("抽牌")
        assert after_draw.stage is Stage.INTERPRET
        assert len(after_draw.context.get("cards") or []) == 3
        reading = after_draw.context.get("reading") or {}
        assert reading.get("one_step")
        assert any("总览" in line for line in after_draw.assistant_texts)

        after_listen = await engine.handle_user("嗯")
        assert after_listen.stage is Stage.CLOSE
        assert any("一步" in line or "可带走" in line for line in after_listen.assistant_texts)

        done = await engine.handle_user("结束")
        assert done.stage is Stage.DONE
        assert done.done

    asyncio.run(scenario())


def test_chitchat_before_question_is_violation():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await engine.start()
        turn = await engine.handle_user("你好")
        assert turn.stage is Stage.GATHER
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
        await engine.handle_user("确认")
        turn = await engine.handle_user("你直接告诉我答案吧")
        assert turn.stage is Stage.DRAW
        assert not turn.context.get("cards")
        assert any(
            m.kind == "violate" and m.name == "interpret_before_draw"
            for m in turn.metrics
        )

    asyncio.run(scenario())


def test_use_original_keeps_raw_question():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await engine.start()
        await engine.handle_user("我该不该换工作？")
        turn = await engine.handle_user("原话")
        assert turn.stage is Stage.DRAW
        assert turn.slots["question"] == "我该不该换工作？"

    asyncio.run(scenario())
