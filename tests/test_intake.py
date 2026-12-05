import asyncio

from play.intake import (
    MAX_INTAKE_PROBES,
    MIN_INTAKE_PROBES,
    TemplateIntakeGuide,
    compose_raw_question,
    next_probe_question,
    process_intake,
    slots_complete,
)


def test_rich_first_utterance_not_ready_until_min_probes():
    turn = process_intake("我该不该换工作？", {}, probes_used=0)
    assert not turn.ready
    assert turn.probes_delta == 1
    assert turn.assistant_text
    assert turn.slot_updates.get("domain") == "工作"


def test_second_probe_can_ready_when_slots_filled():
    slots: dict[str, str] = {}
    t1 = process_intake("我该不该换工作？", slots, probes_used=0)
    slots.update(t1.slot_updates)
    assert not t1.ready
    t2 = process_intake(
        "在犹豫跳槽，下月要答复",
        slots,
        probes_used=MIN_INTAKE_PROBES - 1,
    )
    slots.update(t2.slot_updates)
    # probes_used=1 < MIN 时仍继续；用 probes_used=2 才可 ready
    if not t2.ready:
        t3 = process_intake(
            "留下与离开各要面对什么",
            slots,
            probes_used=MIN_INTAKE_PROBES,
        )
        assert t3.ready
        slots.update(t3.slot_updates)
    assert slots_complete(slots) or slots.get("raw_question")
    assert compose_raw_question(slots)


def test_multi_turn_fills_slots_then_ready():
    slots: dict[str, str] = {}
    t1 = process_intake("最近很烦", slots, probes_used=0)
    assert not t1.ready
    assert t1.probes_delta == 1
    slots.update(t1.slot_updates)

    t2 = process_intake("工作", slots, probes_used=1)
    assert not t2.ready
    slots.update(t2.slot_updates)

    t3 = process_intake("犹豫跳槽，下月要答复", slots, probes_used=2)
    slots.update(t3.slot_updates)
    if not t3.ready:
        t4 = process_intake(
            "我想弄清留下和离开各要面对什么",
            slots,
            probes_used=3,
        )
        assert t4.ready
        slots.update(t4.slot_updates)
    assert compose_raw_question(slots)


def test_probe_cap_forces_ready():
    slots = {"seed": "有点乱", "domain": "自我"}
    turn = process_intake("还是很乱", slots, probes_used=MAX_INTAKE_PROBES)
    assert turn.ready
    assert turn.slot_updates.get("raw_question")


def test_ready_words_force_draw():
    slots = {"seed": "要不要辞职", "domain": "工作", "situation": "现在很累"}
    turn = process_intake("就这样抽吧", slots, probes_used=0)
    assert turn.ready
    assert "raw_question" in turn.slot_updates


def test_confirm_probe_rotates_when_slots_complete():
    slots = {
        "domain": "工作",
        "situation": "犹豫跳槽",
        "want": "我该不该换工作？",
    }
    a = next_probe_question(slots, probes_used=0)
    b = next_probe_question(slots, probes_used=1)
    c = next_probe_question(slots, probes_used=2)
    assert a and b and c
    assert a != b
    assert next_probe_question(slots, probes_used=0, last_assistant=a) != a


def test_template_intake_guide_async():
    async def scenario() -> None:
        guide = TemplateIntakeGuide()
        turn = await guide.turn(
            "我该不该换工作？", {}, probes_used=0, history=[]
        )
        assert not turn.ready
        turn2 = await guide.turn(
            "就这样抽吧",
            {**turn.slot_updates},
            probes_used=1,
            history=[],
        )
        assert turn2.ready

    asyncio.run(scenario())
