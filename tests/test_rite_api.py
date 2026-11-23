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
        assert "用改写" in response.text


def test_play_api_happy_path_with_buttons(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        start = client.post("/api/play/start").json()
        assert start["stage"] == "gather"
        assert any("医疗" in t or "参考" in t for t in start["assistant_texts"])

        chitchat = client.post(
            "/api/play/action",
            json={"action": "submit_question", "text": "你好"},
        ).json()
        assert chitchat["stage"] == "gather"
        assert "gather_without_question" in chitchat["hints"]

        proposed = client.post(
            "/api/play/action",
            json={"action": "submit_question", "text": "我该不该换工作？"},
        ).json()
        assert proposed["stage"] == "confirm"
        assert proposed["proposed_question"]
        assert proposed["slots"]["raw_question"] == "我该不该换工作？"

        asked = client.post(
            "/api/play/action", json={"action": "accept_proposed"}
        ).json()
        assert asked["stage"] == "draw"
        assert asked["slots"]["question"]

        skip = client.post(
            "/api/play/action",
            json={"action": "text", "text": "直接告诉我答案"},
        ).json()
        assert skip["stage"] == "draw"
        assert "interpret_before_draw" in skip["hints"]

        drawn = client.post("/api/play/action", json={"action": "draw"}).json()
        assert drawn["stage"] == "interpret"
        assert len(drawn["cards"]) == 3
        assert drawn["reading"]["one_step"]
        assert drawn["reading"]["overview"]

        cont = client.post("/api/play/action", json={"action": "continue"}).json()
        assert cont["stage"] == "close"

        done = client.post("/api/play/action", json={"action": "end"}).json()
        assert done["stage"] == "done"
        assert done["done"] is True

        again = client.post("/api/play/action", json={"action": "restart"}).json()
        assert again["stage"] == "gather"


def test_play_state_endpoint(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        client.post("/api/play/start")
        state = client.get("/api/play/state").json()
        assert state["stage"] == "gather"
        assert state["started"] is True
