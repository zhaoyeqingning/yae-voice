from play.tools import ToolRegistry, draw_cards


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


def test_registry_unknown_tool():
    result = ToolRegistry().call("nope", {})
    assert result.ok is False
