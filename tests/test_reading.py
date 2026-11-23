import asyncio

import pytest

from play.reading import (
    READING_SYSTEM,
    LlmReader,
    TemplateReader,
    build_reading_prompt,
    parse_reading_text,
    template_reading,
)
from providers.fake import FakeLlm


def test_build_reading_prompt_requires_question_and_cards():
    with pytest.raises(ValueError, match="问题"):
        build_reading_prompt("", [{"position": 1, "name": "星星", "meaning": "希望"}])
    with pytest.raises(ValueError, match="牌面"):
        build_reading_prompt("要不要换工作？", [])


def test_template_reading_has_four_parts_and_card_name():
    parts = template_reading(
        "要不要换工作？",
        [{"position": 1, "name": "战车", "meaning": "推进与意志"}],
    )
    text = parts.as_text()
    assert "换工作" in text
    assert "战车" in text
    assert parts.one_step
    assert parts.overview
    assert parts.synthesis


def test_parse_reading_text():
    raw = (
        "总览：气氛偏推进。\n"
        "逐牌：第1张战车=行动；第2张星星=希望\n"
        "串联：先动起来再校准。\n"
        "一步：今天列出两个可选方案。\n"
    )
    parsed = parse_reading_text(
        raw,
        [
            {"position": 1, "name": "战车", "meaning": "推进"},
            {"position": 2, "name": "星星", "meaning": "希望"},
        ],
    )
    assert parsed is not None
    assert parsed.one_step.startswith("今天")
    assert "战车" in parsed.per_card[0]


def test_llm_reader_falls_back_when_unstructured():
    async def scenario() -> None:
        llm = FakeLlm("随便聊聊天气吧。")
        reader = LlmReader(llm)
        parts = await reader.compose(
            "要不要换工作？",
            [{"position": 1, "name": "战车", "meaning": "推进与意志"}],
        )
        assert "战车" in parts.as_text()
        assert parts.one_step
        assert llm.seen_system == READING_SYSTEM

    asyncio.run(scenario())


def test_template_reader_compose():
    async def scenario() -> None:
        parts = await TemplateReader().compose(
            "失眠怎么办",
            [{"position": 1, "name": "星星", "meaning": "希望与校准"}],
        )
        assert "失眠" in parts.as_text() and "星星" in parts.as_text()

    asyncio.run(scenario())
