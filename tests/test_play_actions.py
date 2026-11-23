import asyncio

from play.engine import Engine
from play.playbooks import DivinationPlaybook
from play.types import Stage
from play.web_session import apply_play_action, turn_to_json, turn_to_sse_events


async def _to_draw(engine: Engine) -> None:
    await apply_play_action(engine, action="start")
    await apply_play_action(
        engine, action="submit_question", text="我该不该换工作？"
    )
    await apply_play_action(engine, action="accept_proposed")


def test_apply_draw_action_emits_cards_and_reading():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await _to_draw(engine)
        turn = await apply_play_action(engine, action="draw")
        assert turn.stage is Stage.INTERPRET
        events = turn_to_sse_events(turn, generation=1)
        types = [e["type"] for e in events]
        assert "play.cards" in types
        assert "play.reading" in types
        payload = turn_to_json(turn, generation=1)
        assert payload["reading"]["one_step"]

    asyncio.run(scenario())


def test_apply_end_reaches_done():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await _to_draw(engine)
        await apply_play_action(engine, action="draw")
        await apply_play_action(engine, action="continue")
        done = await apply_play_action(engine, action="end")
        assert done.done and done.stage is Stage.DONE

    asyncio.run(scenario())
