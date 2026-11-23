import asyncio

import pytest

from play.reading import (
    READING_SYSTEM,
    LlmReader,
    TemplateReader,
    build_reading_prompt,
    template_reading,
)
from providers.fake import FakeLlm


def test_build_reading_prompt_requires_question_and_cards():
    with pytest.raises(ValueError, match="问题"):
        build_reading_prompt("", [{"position": 1, "name": "星星", "meaning": "希望"}])
    with pytest.raises(ValueError, match="牌面"):
        build_reading_prompt("要不要换工作？", [])


def test_template_reading_mentions_question_and_card():
    text = template_reading(
        "要不要换工作？",
        [{"position": 1, "name": "战车", "meaning": "推进与意志"}],
    )
    assert "换工作" in text
    assert "战车" in text


def test_llm_reader_sends_system_and_grounded_prompt():
    async def scenario() -> None:
        llm = FakeLlm("围绕换工作，战车要你推进。")
        reader = LlmReader(llm)
        text = await reader.compose(
            "要不要换工作？",
            [{"position": 1, "name": "战车", "meaning": "推进与意志"}],
        )
        assert text == "围绕换工作，战车要你推进。"
        assert llm.seen_system == READING_SYSTEM
        assert "要不要换工作？" in (llm.seen_user or "")
        assert "战车" in (llm.seen_user or "")

    asyncio.run(scenario())


def test_template_reader_compose():
    async def scenario() -> None:
        text = await TemplateReader().compose(
            "失眠怎么办",
            [{"position": 1, "name": "星星", "meaning": "希望与校准"}],
        )
        assert "失眠" in text and "星星" in text

    asyncio.run(scenario())
