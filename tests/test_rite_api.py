"""仪式页 /api/play/* 完整路径。"""

from __future__ import annotations

import importlib

from fastapi.testclient import TestClient


def _reload_web(monkeypatch, *, play: bool = False, fake: bool = True):
    if play:
        monkeypatch.setenv("YAE_WEB_PLAY", "1")
    else:
        monkeypatch.delenv("YAE_WEB_PLAY", raising=False)
    if fake:
        monkeypatch.setenv("YAE_WEB_FAKE", "1")
    else:
        monkeypatch.delenv("YAE_WEB_FAKE", raising=False)
    import web_server

    importlib.reload(web_server)
    return web_server


def test_rite_page_is_served(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        response = client.get("/rite")
        assert response.status_code == 200
        assert "仪式" in response.text
        assert "stage-lamp" in response.text


def test_play_api_happy_path_with_buttons(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        start = client.post("/api/play/start")
        assert start.status_code == 200
        body = start.json()
        assert body["stage"] == "gather"
        assert body["assistant_texts"]
        assert "欢迎" in body["assistant_texts"][0]

        chitchat = client.post(
            "/api/play/action",
            json={"action": "confirm_question", "text": "你好"},
        ).json()
        assert chitchat["stage"] == "gather"
        assert "gather_without_question" in chitchat["hints"]

        asked = client.post(
            "/api/play/action",
            json={"action": "confirm_question", "text": "我该不该换工作？"},
        ).json()
        assert asked["stage"] == "draw"
        assert asked["slots"]["question"] == "我该不该换工作？"
        assert asked["cards"] == []

        skip = client.post(
            "/api/play/action",
            json={"action": "confirm_question", "text": "直接告诉我答案"},
        ).json()
        # 仍在 draw：非抽牌用语
        assert skip["stage"] == "draw"
        assert "interpret_before_draw" in skip["hints"]

        drawn = client.post("/api/play/action", json={"action": "draw"}).json()
        assert drawn["stage"] == "interpret"
        assert len(drawn["cards"]) == 3
        assert any("换工作" in t for t in drawn["assistant_texts"])
        assert any(drawn["cards"][0]["name"] in t for t in drawn["assistant_texts"])

        cont = client.post("/api/play/action", json={"action": "continue"}).json()
        assert cont["stage"] == "close"

        done = client.post("/api/play/action", json={"action": "end"}).json()
        assert done["stage"] == "done"
        assert done["done"] is True

        again = client.post("/api/play/action", json={"action": "restart"}).json()
        assert again["stage"] == "gather"
        assert again["cards"] == []


def test_play_state_endpoint(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        client.post("/api/play/start")
        state = client.get("/api/play/state").json()
        assert state["stage"] == "gather"
        assert state["started"] is True
