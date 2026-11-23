import os

from fastapi.testclient import TestClient


def test_web_play_mode_happy_path(monkeypatch):
    monkeypatch.setenv("YAE_WEB_PLAY", "1")
    monkeypatch.setenv("YAE_WEB_FAKE", "1")
    # 重新加载模块 lifespan 依赖环境变量
    import importlib

    import web_server

    importlib.reload(web_server)

    with TestClient(web_server.app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["mode"] == "play"

        with client.stream(
            "POST",
            "/api/turns",
            json={"text": "我该不该换工作？"},
        ) as response:
            assert response.status_code == 200
            body = "".join(response.iter_text())
        assert "text.delta" in body
        assert "换工作" in body or "记下了" in body or "欢迎" in body

        with client.stream(
            "POST",
            "/api/turns",
            json={"text": "抽牌"},
        ) as response:
            body = "".join(response.iter_text())
        assert "text.delta" in body
        assert "play.stage" in body

        audio = client.post("/api/turns/audio", content=b"not-a-wav")
        assert audio.status_code == 200
        assert "占卜模式暂只支持文字" in audio.text

    monkeypatch.delenv("YAE_WEB_PLAY", raising=False)
    monkeypatch.delenv("YAE_WEB_FAKE", raising=False)
    importlib.reload(web_server)


def test_play_disabled_by_default(monkeypatch):
    monkeypatch.delenv("YAE_WEB_PLAY", raising=False)
    monkeypatch.setenv("YAE_WEB_FAKE", "1")
    import importlib

    import web_server

    importlib.reload(web_server)
    with TestClient(web_server.app) as client:
        assert client.get("/api/health").json()["mode"] == "fake"
    monkeypatch.delenv("YAE_WEB_FAKE", raising=False)
    importlib.reload(web_server)
