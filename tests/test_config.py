from pathlib import Path

from providers.config import load_settings


def test_default_llm_model_is_gemini(tmp_path: Path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("LLM_API_KEY=test-key\n", encoding="utf-8")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("TTS_MODEL", raising=False)
    settings = load_settings(env)
    assert settings.llm_model == "gemini-3.7-flash"
    assert settings.llm_api_key == "test-key"


def test_default_tts_model_is_gpt_4o_mini_tts(tmp_path: Path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("LLM_API_KEY=test-key\n", encoding="utf-8")
    monkeypatch.delenv("TTS_MODEL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    settings = load_settings(env)
    assert settings.tts_model == "gpt-4o-mini-tts"


def test_xfyun_keys_are_optional(tmp_path: Path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text(
        "LLM_API_KEY=test-key\nLLM_MODEL=gemini-3.7-flash\n",
        encoding="utf-8",
    )
    for name in ("XFYUN_APPID", "XFYUN_API_KEY", "XFYUN_API_SECRET", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    settings = load_settings(env)
    assert settings.xfyun_app_id == ""
    assert settings.llm_model == "gemini-3.7-flash"
