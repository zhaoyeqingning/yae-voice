import asyncio

from play.coaching import TemplateCoach


def test_template_coach_rewrites_yes_no_job_question():
    async def scenario() -> None:
        proposal = await TemplateCoach().propose("我该不该换工作？")
        assert proposal.original == "我该不该换工作？"
        assert "工作" in proposal.proposed
        assert "该不该" not in proposal.proposed
        assert proposal.reason

    asyncio.run(scenario())


def test_template_coach_rejects_empty():
    async def scenario() -> None:
        try:
            await TemplateCoach().propose("  ")
            assert False, "should raise"
        except ValueError as exc:
            assert "原话" in str(exc)

    asyncio.run(scenario())
