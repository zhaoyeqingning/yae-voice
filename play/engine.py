"""通用编排引擎：阶段推进、槽位、工具调用与指标。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from play.coaching import QuestionCoach, TemplateCoach
from play.reading import ReadingProvider, TemplateReader
from play.tools import ToolRegistry
from play.types import MetricEvent, Stage, ToolCall, ToolResult


@dataclass
class TurnResult:
    assistant_texts: list[str]
    stage: Stage
    slots: dict[str, str]
    context: dict[str, Any]
    tool_results: list[ToolResult] = field(default_factory=list)
    metrics: list[MetricEvent] = field(default_factory=list)
    done: bool = False


class Playbook(Protocol):
    name: str

    def initial_stage(self) -> Stage: ...

    def on_enter(self, stage: Stage, slots: dict[str, str], context: dict[str, Any]) -> list[str]: ...

    def handle(
        self,
        stage: Stage,
        user_text: str,
        slots: dict[str, str],
        context: dict[str, Any],
    ) -> PlaybookDecision: ...


@dataclass
class PlaybookDecision:
    assistant_texts: list[str] = field(default_factory=list)
    slot_updates: dict[str, str] = field(default_factory=dict)
    tool_calls: list[ToolCall] = field(default_factory=list)
    next_stage: Stage | None = None
    context_updates: dict[str, Any] = field(default_factory=dict)
    violate: str = ""


class Engine:
    def __init__(
        self,
        playbook: Playbook,
        tools: ToolRegistry | None = None,
        reader: ReadingProvider | None = None,
        coach: QuestionCoach | None = None,
    ) -> None:
        self.playbook = playbook
        self.tools = tools or ToolRegistry()
        self.reader: ReadingProvider = reader or TemplateReader()
        self.coach: QuestionCoach = coach or TemplateCoach()
        self.stage = playbook.initial_stage()
        self.slots: dict[str, str] = {}
        self.context: dict[str, Any] = {}
        self.metrics: list[MetricEvent] = []
        self._started = False

    async def start(self) -> TurnResult:
        if self._started:
            return self._snapshot([])
        self._started = True
        self._emit("stage_enter", self.stage)
        lines = await self._lines_for_stage(self.stage)
        return self._snapshot(lines)

    async def handle_user(self, text: str) -> TurnResult:
        if not self._started:
            boot = await self.start()
            if not (text or "").strip():
                return boot
        if self.stage is Stage.DONE:
            return self._snapshot(["这一局已经结束了。想再来可以重新开一场。"], done=True)

        user = (text or "").strip()
        decision = self.playbook.handle(self.stage, user, dict(self.slots), dict(self.context))
        turn_metrics: list[MetricEvent] = []
        tool_results: list[ToolResult] = []
        lines = list(decision.assistant_texts)

        if decision.violate:
            event = MetricEvent(
                kind="violate",
                stage=self.stage.value,
                name=decision.violate,
                ok=False,
            )
            self.metrics.append(event)
            turn_metrics.append(event)

        for key, value in decision.slot_updates.items():
            self.slots[key] = value
            event = MetricEvent(
                kind="slot_fill",
                stage=self.stage.value,
                name=key,
                ok=True,
                detail={"value": value},
            )
            self.metrics.append(event)
            turn_metrics.append(event)

        for call in decision.tool_calls:
            result = self.tools.call(call.name, call.arguments)
            tool_results.append(result)
            event = MetricEvent(
                kind="tool_call",
                stage=self.stage.value,
                name=call.name,
                ok=result.ok,
                detail={
                    "arguments": call.arguments,
                    "output": result.output,
                    "error": result.error,
                },
            )
            self.metrics.append(event)
            turn_metrics.append(event)
            if result.ok and call.name == "draw_cards":
                self.context["cards"] = result.output.get("cards") or []

        self.context.update(decision.context_updates)

        if decision.next_stage is not None and decision.next_stage is not self.stage:
            self._emit("stage_complete", self.stage, sink=turn_metrics)
            self.stage = decision.next_stage
            self._emit("stage_enter", self.stage, sink=turn_metrics)
            lines.extend(await self._lines_for_stage(self.stage))
            if self.stage is Stage.DONE:
                done_event = MetricEvent(
                    kind="session_complete",
                    stage=Stage.DONE.value,
                    name=self.playbook.name,
                    ok=True,
                )
                self.metrics.append(done_event)
                turn_metrics.append(done_event)

        return TurnResult(
            assistant_texts=lines,
            stage=self.stage,
            slots=dict(self.slots),
            context=dict(self.context),
            tool_results=tool_results,
            metrics=turn_metrics,
            done=self.stage is Stage.DONE,
        )

    async def _ensure_model_question(self, stage: Stage) -> str | None:
        """静默改写：界面用 raw_question，解读用 question（改写结果）。"""
        if self.slots.get("question"):
            return None
        raw = (self.slots.get("raw_question") or self.slots.get("seed") or "").strip()
        try:
            proposal = await self.coach.propose(raw)
        except ValueError as exc:
            event = MetricEvent(
                kind="violate",
                stage=stage.value,
                name="coach_missing_raw",
                ok=False,
                detail={"error": str(exc)},
            )
            self.metrics.append(event)
            return f"还不能成问：{exc}"
        self.context["proposed_question"] = proposal.proposed
        self.context["propose_reason"] = proposal.reason
        self.slots["question"] = proposal.proposed
        event = MetricEvent(
            kind="tool_call",
            stage=stage.value,
            name="propose_question",
            ok=True,
            detail={
                "original": proposal.original,
                "proposed": proposal.proposed,
            },
        )
        self.metrics.append(event)
        fill = MetricEvent(
            kind="slot_fill",
            stage=stage.value,
            name="question",
            ok=True,
            detail={"value": proposal.proposed, "source": "coach"},
        )
        self.metrics.append(fill)
        return None

    async def _lines_for_stage(self, stage: Stage) -> list[str]:
        if stage is Stage.DRAW:
            err = await self._ensure_model_question(stage)
            if err:
                return [err]
            return list(self.playbook.on_enter(stage, self.slots, self.context))

        if stage is Stage.INTERPRET:
            question = self.slots.get("question", "")
            cards = list(self.context.get("cards") or [])
            try:
                reading = await self.reader.compose(question, cards)
            except ValueError as exc:
                event = MetricEvent(
                    kind="violate",
                    stage=stage.value,
                    name="reading_missing_context",
                    ok=False,
                    detail={"error": str(exc)},
                )
                self.metrics.append(event)
                return [f"还不能解读：{exc}"]
            self.context["reading"] = reading.as_dict()
            event = MetricEvent(
                kind="tool_call",
                stage=stage.value,
                name="compose_reading",
                ok=True,
                detail={"chars": len(reading.as_text()), "one_step": reading.one_step},
            )
            self.metrics.append(event)
            return [reading.as_text()]

        return list(self.playbook.on_enter(stage, self.slots, self.context))

    def _emit(
        self,
        kind: str,
        stage: Stage,
        *,
        sink: list[MetricEvent] | None = None,
        ok: bool = True,
    ) -> None:
        event = MetricEvent(kind=kind, stage=stage.value, ok=ok)
        self.metrics.append(event)
        if sink is not None:
            sink.append(event)

    def _snapshot(self, lines: list[str], *, done: bool = False) -> TurnResult:
        return TurnResult(
            assistant_texts=lines,
            stage=self.stage,
            slots=dict(self.slots),
            context=dict(self.context),
            done=done or self.stage is Stage.DONE,
        )
