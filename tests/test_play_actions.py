import asyncio

from play.engine import Engine
from play.playbooks import DivinationPlaybook
from play.types import Stage
from play.web_session import apply_play_action, turn_to_json, turn_to_sse_events


async def _submit_to_interpret(engine: Engine) -> None:
    await apply_play_action(engine, action="start")
    await apply_play_action(
        engine, action="submit_question", text="我该不该换工作？"
    )


def test_submit_question_auto_draws_and_reads():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await apply_play_action(engine, action="start")
        turn = await apply_play_action(
            engine, action="submit_question", text="我该不该换工作？"
        )
        assert turn.stage is Stage.INTERPRET
        assert turn.slots["raw_question"]
        assert turn.slots["question"]
        events = turn_to_sse_events(turn, generation=1)
        types = [e["type"] for e in events]
        assert "play.cards" in types
        assert "play.reading" in types
        payload = turn_to_json(turn, generation=1)
        assert payload["display_question"]
        assert payload["reading"]["one_step"]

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
        await _submit_to_interpret(engine)
        await apply_play_action(engine, action="continue")
        done = await apply_play_action(engine, action="end")
        assert done.done and done.stage is Stage.DONE

    asyncio.run(scenario())
