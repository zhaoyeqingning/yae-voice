import asyncio

from play.engine import Engine
from play.playbooks import DivinationPlaybook
from play.types import Stage
from play.web_session import apply_play_action, turn_to_json, turn_to_sse_events


def test_apply_draw_action_emits_cards_in_events():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await apply_play_action(engine, action="start")
        await apply_play_action(
            engine, action="confirm_question", text="我该不该换工作？"
        )
        turn = await apply_play_action(engine, action="draw")
        assert turn.stage is Stage.INTERPRET
        events = turn_to_sse_events(turn, generation=1)
        types = [e["type"] for e in events]
        assert "play.cards" in types
        cards_event = next(e for e in events if e["type"] == "play.cards")
        assert len(cards_event["cards"]) == 3
        payload = turn_to_json(turn, generation=1)
        assert payload["stage"] == "interpret"
        assert len(payload["cards"]) == 3

    asyncio.run(scenario())


def test_apply_end_reaches_done():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await apply_play_action(engine, action="start")
        await apply_play_action(engine, action="confirm_question", text="失眠怎么办")
        await apply_play_action(engine, action="draw")
        await apply_play_action(engine, action="continue")
        done = await apply_play_action(engine, action="end")
        assert done.done and done.stage is Stage.DONE

    asyncio.run(scenario())
