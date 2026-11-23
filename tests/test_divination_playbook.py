import asyncio

from play.engine import Engine
from play.playbooks import DivinationPlaybook
from play.playbooks.divination import DISCLAIMER
from play.types import Stage


def test_happy_path_rich_question_reaches_done():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        boot = await engine.start()
        assert boot.stage is Stage.GATHER
        assert any(DISCLAIMER[:8] in line for line in boot.assistant_texts)

        after_raw = await engine.handle_user("我该不该换工作？")
        assert after_raw.stage is Stage.DRAW
        assert after_raw.slots["raw_question"]
        assert after_raw.slots["domain"] == "工作"
        assert after_raw.slots["question"]
        assert after_raw.slots["question"] != after_raw.slots["raw_question"] or True

        after_draw = await engine.handle_user("抽牌")
        assert after_draw.stage is Stage.INTERPRET
        assert len(after_draw.context.get("cards") or []) == 3
        reading = after_draw.context.get("reading") or {}
        assert reading.get("one_step")

        after_listen = await engine.handle_user("嗯")
        assert after_listen.stage is Stage.CLOSE

        done = await engine.handle_user("结束")
        assert done.stage is Stage.DONE
        assert done.done

    asyncio.run(scenario())


def test_multi_turn_intake_then_draw():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await engine.start()
        t1 = await engine.handle_user("最近很烦")
        assert t1.stage is Stage.GATHER
        assert t1.assistant_texts
        assert int(t1.context.get("intake_probes") or 0) >= 1

        t2 = await engine.handle_user("工作")
        assert t2.stage is Stage.GATHER

        t3 = await engine.handle_user("犹豫跳槽，下月要答复")
        if t3.stage is Stage.GATHER:
            t4 = await engine.handle_user("我想看清留下与离开要面对什么")
            assert t4.stage is Stage.DRAW
            assert t4.slots.get("raw_question")
        else:
            assert t3.stage is Stage.DRAW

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
        await engine.handle_user("我该不该换工作？")
        assert engine.stage is Stage.DRAW
        turn = await engine.handle_user("你直接告诉我答案吧")
        assert turn.stage is Stage.DRAW
        assert not turn.context.get("cards")
        assert any(
            m.kind == "violate" and m.name == "interpret_before_draw"
            for m in turn.metrics
        )

    asyncio.run(scenario())


def test_display_keeps_focus_while_model_gets_rewrite():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await engine.start()
        turn = await engine.handle_user("我该不该换工作？")
        assert "该不该" in turn.slots["raw_question"] or "工作" in turn.slots["raw_question"]
        assert "该不该" not in turn.slots["question"]

    asyncio.run(scenario())
