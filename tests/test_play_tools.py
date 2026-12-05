from play.tools import ToolRegistry, draw_cards, reveal_spread, shuffle_spread


def test_draw_cards_returns_n_cards_with_seed():
    first = draw_cards({"n": 3, "seed": 7})
    second = draw_cards({"n": 3, "seed": 7})
    assert first.ok and second.ok
    assert first.output["cards"] == second.output["cards"]
    assert len(first.output["cards"]) == 3
    assert first.output["cards"][0]["name"]


def test_draw_cards_rejects_bad_n():
    result = draw_cards({"n": 9})
    assert result.ok is False


def test_shuffle_then_reveal_uses_only_chosen_slots():
    spread = shuffle_spread(
        {
            "deck": [("甲", "一"), ("乙", "二"), ("丙", "三"), ("丁", "四")],
            "n": 4,
            "seed": 3,
        }
    )
    assert spread.ok
    faces = spread.output["spread"]
    again = shuffle_spread(
        {
            "deck": [("甲", "一"), ("乙", "二"), ("丙", "三"), ("丁", "四")],
            "n": 4,
            "seed": 3,
        }
    )
    assert [item["name"] for item in again.output["spread"]] == [
        item["name"] for item in faces
    ]
    revealed = reveal_spread({"spread": faces, "positions": [1, 3]})
    assert revealed.ok
    assert [card["name"] for card in revealed.output["cards"]] == [
        faces[1]["name"],
        faces[3]["name"],
    ]
    assert revealed.output["cards"][0]["position"] == 1


def test_reveal_rejects_a_slot_outside_the_spread():
    result = reveal_spread(
        {"spread": [{"name": "甲", "meaning": "一"}], "positions": [2]}
    )
    assert not result.ok


def test_registry_unknown_tool():
    result = ToolRegistry().call("nope", {})
    assert result.ok is False
