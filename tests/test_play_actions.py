import asyncio

from play.engine import Engine
from play.playbooks import DivinationPlaybook
from play.types import Stage
from play.web_session import apply_play_action, turn_to_json, turn_to_sse_events


async def _intake_to_draw(engine: Engine):
    await apply_play_action(engine, action="start")
    await apply_play_action(
        engine, action="submit_question", text="我该不该换工作？"
    )
    turn = await apply_play_action(
        engine, action="submit_question", text="在犹豫，下月要答复"
    )
    if turn.stage is Stage.GATHER:
        turn = await apply_play_action(
            engine,
            action="submit_question",
            text="我想看清留下与离开要面对什么",
        )
    assert turn.stage is Stage.DRAW
    assert turn.context.get("spread")
    assert not turn.context.get("cards")
    return turn


async def _intake_to_interpret(engine: Engine) -> None:
    await _intake_to_draw(engine)
    turn = await apply_play_action(
        engine, action="pick", positions=[0, 1, 2]
    )
    assert turn.stage is Stage.INTERPRET
    assert len(turn.context.get("cards") or []) == 3
    assert turn.context.get("reading")


def test_submit_question_waits_for_a_pick_before_reading():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await _intake_to_interpret(engine)
        turn = type(
            "Snap",
            (),
            {
                "stage": engine.stage,
                "slots": dict(engine.slots),
                "context": dict(engine.context),
                "assistant_texts": ["ok"],
                "done": False,
                "metrics": [],
                "tool_results": [],
            },
        )()
        # TurnResult-like for helpers
        from play.engine import TurnResult

        snap = TurnResult(
            assistant_texts=["ok"],
            stage=engine.stage,
            slots=dict(engine.slots),
            context=dict(engine.context),
        )
        events = turn_to_sse_events(snap, generation=1)
        types = [e["type"] for e in events]
        assert "play.cards" in types
        assert "play.reading" in types
        payload = turn_to_json(snap, generation=1)
        assert payload["display_question"]
        assert payload["reading"]["one_step"]
        assert "asr_available" in payload

    asyncio.run(scenario())


def test_multi_turn_submit_stays_in_gather_until_ready():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await apply_play_action(engine, action="start")
        mid = await apply_play_action(
            engine, action="submit_question", text="最近很烦"
        )
        assert mid.stage is Stage.GATHER
        assert mid.assistant_texts
        payload = turn_to_json(mid, generation=1)
        assert payload["display_question"]

    asyncio.run(scenario())


def test_apply_end_reaches_done():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await _intake_to_interpret(engine)
        await apply_play_action(engine, action="continue")
        done = await apply_play_action(engine, action="end")
        assert done.done and done.stage is Stage.DONE

    asyncio.run(scenario())
