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
        monkeypatch.setenv("YAE_PLAY_TEMPLATE", "1")
        monkeypatch.delenv("YAE_PLAY_LLM", raising=False)
    else:
        monkeypatch.delenv("YAE_WEB_FAKE", raising=False)
        monkeypatch.delenv("YAE_PLAY_TEMPLATE", raising=False)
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
        assert "洗牌中" in response.text
        assert "追问" in response.text
        assert "用改写" not in response.text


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

        probe = client.post(
            "/api/play/action",
            json={"action": "submit_question", "text": "最近很烦"},
        ).json()
        assert probe["stage"] == "gather"
        assert probe["assistant_texts"]

        client.post("/api/play/action", json={"action": "restart"})
        first = client.post(
            "/api/play/action",
            json={"action": "submit_question", "text": "我该不该换工作？"},
        ).json()
        assert first["stage"] == "gather"

        second = client.post(
            "/api/play/action",
            json={"action": "submit_question", "text": "在犹豫，下月要答复"},
        ).json()
        if second["stage"] == "gather":
            drawn = client.post(
                "/api/play/action",
                json={
                    "action": "submit_question",
                    "text": "我想看清留下与离开要面对什么",
                },
            ).json()
        else:
            drawn = second
        assert drawn["stage"] == "interpret"
        assert drawn["display_question"]
        assert drawn["slots"]["raw_question"]
        assert len(drawn["cards"]) == 3
        assert drawn["reading"]["one_step"]

        cont = client.post(
            "/api/play/action", json={"action": "continue"}
        ).json()
        assert cont["stage"] == "close"

        done = client.post("/api/play/action", json={"action": "end"}).json()
        assert done["stage"] == "done"
        assert done["done"] is True

        again = client.post(
            "/api/play/action", json={"action": "restart"}
        ).json()
        assert again["stage"] == "gather"


def test_play_state_endpoint(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        client.post("/api/play/start")
        state = client.get("/api/play/state").json()
        assert state["stage"] == "gather"
        assert state["started"] is True
