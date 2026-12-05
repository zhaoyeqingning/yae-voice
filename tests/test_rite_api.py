"""仪式页 /api/play/* 完整路径。"""

from __future__ import annotations

import importlib
import io
import wave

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
        assert "tale-bubbles" in response.text
        assert 'id="table" aria-label="牌阵" hidden' in response.text
        assert 'id="btn-close-reading"' in response.text
        assert 'id="btn-home"' in response.text
        assert 'id="btn-stick-tube"' in response.text
        assert "Enter 确认" not in response.text
        assert "reader-badge" not in response.text
        assert "用改写" not in response.text


def test_play_api_happy_path_with_buttons(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        start = client.post("/api/play/start").json()
        assert start["stage"] == "gather"
        assert start["asr_available"] is False
        assert any("抽三张" in t for t in start["assistant_texts"])
        assert any("陪你" in t for t in start["assistant_texts"])
        assert all("医嘱" not in t and "不算命" not in t for t in start["assistant_texts"])
        assert all("开始前说明" not in t for t in start["assistant_texts"])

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
            spread = client.post(
                "/api/play/action",
                json={
                    "action": "submit_question",
                    "text": "我想看清留下与离开要面对什么",
                },
            ).json()
        else:
            spread = second
        assert spread["stage"] == "draw"
        assert spread["can_draw"] is True
        assert spread["spread_size"] >= 3
        assert spread["cards"] == []
        assert "可以抽了" in " ".join(spread["assistant_texts"])

        drawn = client.post(
            "/api/play/action",
            json={"action": "pick", "positions": [0, 1, 2]},
        ).json()
        assert drawn["stage"] == "interpret"
        assert drawn["display_question"]
        assert drawn["slots"]["raw_question"]
        assert len(drawn["cards"]) == 3
        assert drawn["reading"]["one_step"]
        joined = " ".join(drawn["reading"]["per_card"])
        assert "领域在" not in joined
        assert any(card["name"] in joined for card in drawn["cards"])
        # 翻开后停在解读，由前端再点收束
        assert drawn["stage"] == "interpret"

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


def _wav_bytes() -> bytes:
    pcm = b"\x00\x01" * 2000
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(pcm)
    return buffer.getvalue()


def _ask_until_draw(client: TestClient) -> dict:
    client.post(
        "/api/play/action",
        json={"action": "submit_question", "text": "我该不该换工作？"},
    )
    second = client.post(
        "/api/play/action",
        json={"action": "submit_question", "text": "在犹豫，下月要答复"},
    ).json()
    if second["stage"] == "gather":
        second = client.post(
            "/api/play/action",
            json={
                "action": "submit_question",
                "text": "我想看清留下与离开要面对什么",
            },
        ).json()
    return second


def test_play_state_endpoint(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        client.post("/api/play/start")
        state = client.get("/api/play/state").json()
        assert state["stage"] == "gather"
        assert state["play_id"] == "tarot"
        assert "slots" in state
        assert "can_draw" in state


def test_rite_audio_without_asr_is_honest(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        client.post("/api/play/start")
        short = client.post("/api/play/audio", content=b"not-a-wav")
        assert short.status_code == 400

        heard = client.post(
            "/api/play/audio",
            content=_wav_bytes(),
            headers={"Content-Type": "audio/wav"},
        )
        assert heard.status_code == 503
        assert "未配置" in heard.json()["error"]


def test_rite_audio_override_returns_transcript_only(monkeypatch):
    monkeypatch.setenv("YAE_RITE_ASR_TEXT", "今天应不应该打三角洲")
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        client.post("/api/play/start")
        heard = client.post(
            "/api/play/audio",
            content=_wav_bytes(),
            headers={"Content-Type": "audio/wav"},
        )
        assert heard.status_code == 200
        body = heard.json()
        assert body["transcript"] == "今天应不应该打三角洲"
        assert "stage" not in body
        assert isinstance(body["asr_ms"], int)
    monkeypatch.delenv("YAE_RITE_ASR_TEXT", raising=False)


def test_play_tts_and_event(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        spoken = client.post(
            "/api/play/tts", json={"text": "今天挂着什么，说一句就行。"}
        )
        assert spoken.status_code == 200
        assert spoken.json()["tts_b64"]

        event = client.post(
            "/api/play/event",
            json={"name": "spread_shown", "detail": {"size": 12}, "play": "tarot"},
        )
        assert event.status_code == 200
        assert event.json()["ok"] is True


def test_demo_seed_reproduces_spread(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        client.post("/api/play/start?play=tarot&seed=7")
        first = _ask_until_draw(client)
        a = client.post(
            "/api/play/action", json={"action": "pick", "positions": [0, 1, 2]}
        ).json()
        names_a = [c["name"] for c in a["cards"]]

        client.post("/api/play/start?play=tarot&seed=7")
        _ask_until_draw(client)
        b = client.post(
            "/api/play/action", json={"action": "pick", "positions": [0, 1, 2]}
        ).json()
        assert [c["name"] for c in b["cards"]] == names_a
        assert first["can_draw"] is True


def test_stick_and_dream_are_reskins(monkeypatch):
    web_server = _reload_web(monkeypatch, play=False, fake=True)
    with TestClient(web_server.app) as client:
        stick = client.post("/api/play/start?play=stick").json()
        assert stick["play_id"] == "stick"
        assert stick["pick_count"] == 1
        assert "签" in "".join(stick["assistant_texts"])
        spread = _ask_until_draw(client)
        assert spread["stage"] == "draw"
        assert spread["pick_count"] == 1
        drawn = client.post(
            "/api/play/action", json={"action": "pick", "positions": [0]}
        ).json()
        assert drawn["stage"] == "interpret"
        assert len(drawn["cards"]) == 1
        assert "支" in drawn["reading"]["per_card"][0]

        dream = client.post("/api/play/start?play=dream").json()
        assert dream["play_id"] == "dream"
        assert dream["stage_labels"]["draw"] == "点选"
        spread = _ask_until_draw(client)
        assert spread["pick_count"] == 3
        drawn = client.post(
            "/api/play/action",
            json={"action": "pick", "positions": [0, 1, 2]},
        ).json()
        assert drawn["stage"] == "interpret"
        assert len(drawn["cards"]) == 3
        assert "今晚" in drawn["reading"]["one_step"]
