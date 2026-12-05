import asyncio

import pytest

from play.reading import (
    READING_SYSTEM,
    LlmReader,
    TemplateReader,
    build_reading_prompt,
    parse_reading_text,
    reading_system,
    template_reading,
)
from providers.fake import FakeLlm


def test_build_reading_prompt_requires_question_and_cards():
    with pytest.raises(ValueError, match="问题"):
        build_reading_prompt("", [{"position": 1, "name": "星星", "meaning": "希望"}])
    with pytest.raises(ValueError, match="牌面"):
        build_reading_prompt("要不要换工作？", [])


def test_prompt_includes_intake_slots():
    prompt = build_reading_prompt(
        "要不要换工作？",
        [{"position": 1, "name": "战车", "meaning": "推进"}],
        {"domain": "工作", "situation": "下月要答复", "want": "看清留下与离开"},
    )
    assert "领域在工作" in prompt
    assert "下月要答复" in prompt
    assert "看清留下与离开" in prompt
    assert "仅供你参考" in prompt


def test_template_reading_keeps_slots_off_screen():
    parts = template_reading(
        "要不要换工作？",
        [{"position": 1, "name": "战车", "meaning": "推进与意志"}],
        {"domain": "工作", "situation": "下月要答复", "want": "看清留下与离开"},
    )
    assert "战车" in parts.per_card[0]
    assert "推进与意志" in parts.per_card[0]
    assert "领域在" not in parts.per_card[0]
    assert "现状是" not in parts.as_text()
    assert "看清留下与离开" in parts.per_card[0]


def test_template_per_card_tails_rotate():
    parts = template_reading(
        "要不要换工作？",
        [
            {"position": 1, "name": "恋人", "meaning": "选择"},
            {"position": 2, "name": "女祭司", "meaning": "直觉"},
            {"position": 3, "name": "战车", "meaning": "推进"},
        ],
        {"want": "看清留下与离开"},
    )
    assert len(parts.per_card) == 3
    assert parts.per_card[0] != parts.per_card[1]
    assert "先停在这一角" in parts.per_card[0]
    assert "先摸清这一头" in parts.per_card[1]
    assert "先承认这一侧" in parts.per_card[2]
    assert all("先看清这一角" not in line for line in parts.per_card)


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


def test_reading_system_follows_count_and_unit():
    one = reading_system(count=1, unit="支")
    assert "这一支" in one
    assert "三张" not in one
    three = reading_system(count=3, unit="张")
    assert "这3张" in three
    assert three == READING_SYSTEM or "这3张" in READING_SYSTEM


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
            unit="张",
        )
        assert "战车" in parts.as_text()
        assert parts.one_step
        assert "这一张" in (llm.seen_system or "")

    asyncio.run(scenario())


def test_llm_reader_system_uses_stick_unit():
    async def scenario() -> None:
        llm = FakeLlm("随便聊聊天气吧。")
        reader = LlmReader(llm)
        await reader.compose(
            "要不要换工作？",
            [{"position": 1, "name": "上上 · 风行", "meaning": "顺势"}],
            unit="支",
        )
        assert "这一支" in (llm.seen_system or "")

    asyncio.run(scenario())


def test_template_reader_compose():
    async def scenario() -> None:
        parts = await TemplateReader().compose(
            "失眠怎么办",
            [{"position": 1, "name": "星星", "meaning": "希望与校准"}],
        )
        assert "失眠" in parts.as_text() and "星星" in parts.as_text()

    asyncio.run(scenario())
