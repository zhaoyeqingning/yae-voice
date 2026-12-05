"""通用编排引擎：阶段推进、槽位、工具调用与指标。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from play.coaching import QuestionCoach, TemplateCoach
from play.intake import (
    MAX_HISTORY,
    MAX_INTAKE_PROBES,
    MIN_INTAKE_PROBES,
    IntakeGuide,
    TemplateIntakeGuide,
    compose_raw_question,
    force_ready_slots,
    is_chitchat,
    looks_like_blocked,
    next_probe_question,
    slots_complete,
    wants_ready,
)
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
        intake: IntakeGuide | None = None,
    ) -> None:
        self.playbook = playbook
        self.tools = tools or ToolRegistry()
        self.reader: ReadingProvider = reader or TemplateReader()
        self.coach: QuestionCoach = coach or TemplateCoach()
        self.intake: IntakeGuide = intake or TemplateIntakeGuide()
        self.stage = playbook.initial_stage()
        self.slots: dict[str, str] = {}
        self.context: dict[str, Any] = {}
        self.metrics: list[MetricEvent] = []
        self._started = False
        self._apply_theme_context()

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
        if self.stage is Stage.GATHER:
            decision = await self._gather_decision(user)
        else:
            decision = self.playbook.handle(
                self.stage, user, dict(self.slots), dict(self.context)
            )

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

        tool_failed = False
        for call in decision.tool_calls:
            arguments = dict(call.arguments)
            if call.name == "reveal_spread":
                arguments["spread"] = list(self.context.get("spread") or [])
            result = self.tools.call(call.name, arguments)
            tool_results.append(result)
            event = MetricEvent(
                kind="tool_call",
                stage=self.stage.value,
                name=call.name,
                ok=result.ok,
                detail={
                    "arguments": arguments,
                    "output": result.output,
                    "error": result.error,
                },
            )
            self.metrics.append(event)
            turn_metrics.append(event)
            if not result.ok:
                tool_failed = True
                if result.error:
                    lines.append(result.error)
                continue
            if call.name in {"draw_cards", "reveal_spread"}:
                self.context["cards"] = result.output.get("cards") or []
            if call.name == "shuffle_spread":
                self.context["spread"] = result.output.get("spread") or []

        self.context.update(decision.context_updates)

        if (
            not tool_failed
            and decision.next_stage is not None
            and decision.next_stage is not self.stage
        ):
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

    async def _gather_decision(self, user: str) -> PlaybookDecision:
        """采集主路径：IntakeGuide（LLM 或模板）+ 代码门禁。"""
        if is_chitchat(user, self.slots):
            return PlaybookDecision(
                assistant_texts=["我在。今天心里挂着的，用一句话丢给我就好。"],
                violate="gather_without_question",
            )
        blocked = looks_like_blocked(user)
        if blocked:
            return PlaybookDecision(
                assistant_texts=[blocked],
                violate="gather_blocked_topic",
            )

        probes = int(self.context.get("intake_probes") or 0)
        history = list(self.context.get("intake_history") or [])
        turn = await self.intake.turn(
            user,
            dict(self.slots),
            probes_used=probes,
            history=history,
        )

        spoken = self._speak(turn.assistant_text)
        history = history + [{"role": "user", "text": user}]
        if spoken:
            history.append({"role": "assistant", "text": spoken})
        history = history[-MAX_HISTORY:]

        ctx: dict[str, Any] = {"intake_history": history}
        new_probes = probes + (turn.probes_delta or 0)
        ctx["intake_probes"] = new_probes

        updates = dict(turn.slot_updates)
        merged = {**self.slots, **updates}
        ready = turn.ready
        user_close = wants_ready(user)
        can_finish = (
            user_close
            or new_probes >= MIN_INTAKE_PROBES
            or new_probes >= MAX_INTAKE_PROBES
        )

        # 未满最少轮次且非用户收口：压住过早 READY，继续追问
        if (ready or new_probes >= MAX_INTAKE_PROBES) and not can_finish:
            probe = spoken or self._speak(
                next_probe_question(merged, probes_used=new_probes)
            )
            # 槽齐强制轮：避免主题把确认句又压回同一句 probe_more
            if slots_complete(merged) and history:
                last_a = ""
                for item in reversed(history):
                    if item.get("role") == "assistant":
                        last_a = (item.get("text") or "").strip()
                        break
                if probe and last_a and probe.strip() == last_a:
                    probe = self._speak(
                        next_probe_question(
                            merged,
                            probes_used=new_probes + 1,
                            last_assistant=last_a,
                        )
                    )
            if turn.probes_delta == 0:
                new_probes = probes + 1
                ctx["intake_probes"] = new_probes
            if probe and (
                not history or history[-1].get("role") != "assistant"
            ):
                history = (history + [{"role": "assistant", "text": probe}])[
                    -MAX_HISTORY:
                ]
                ctx["intake_history"] = history
            return PlaybookDecision(
                assistant_texts=[probe] if probe else [],
                slot_updates=updates,
                context_updates=ctx,
                violate=turn.violate,
            )

        if ready or new_probes >= MAX_INTAKE_PROBES or user_close:
            if not slots_complete(merged) or not (
                merged.get("raw_question") or ""
            ).strip():
                updates.update(force_ready_slots(merged, user))
            elif not (updates.get("raw_question") or merged.get("raw_question")):
                updates["raw_question"] = compose_raw_question(
                    {**merged, **updates}
                )
            return PlaybookDecision(
                assistant_texts=[],
                slot_updates=updates,
                context_updates=ctx,
                next_stage=Stage.DRAW,
                violate=turn.violate,
            )

        texts = [spoken] if spoken else []
        return PlaybookDecision(
            assistant_texts=texts,
            slot_updates=updates,
            context_updates=ctx,
            violate=turn.violate,
        )

    async def _ensure_model_question(self, stage: Stage) -> str | None:
        """静默改写：界面用 raw_question，解读用 question（改写结果）。"""
        if self.slots.get("question"):
            return None
        raw = (self.slots.get("raw_question") or self.slots.get("seed") or "").strip()
        try:
            proposal = await self.coach.propose(raw)
        except Exception as exc:  # noqa: BLE001 — 成问失败不丢抽签阶段
            event = MetricEvent(
                kind="violate",
                stage=stage.value,
                name="coach_missing_raw",
                ok=False,
                detail={"error": str(exc)},
            )
            self.metrics.append(event)
            if raw:
                # 上游抖一下时用原话顶上，保证仍能进摇签/抽牌
                self.slots["question"] = raw
                self.context["proposed_question"] = raw
                self.context["propose_reason"] = "fallback_raw"
                return None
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
            self._ensure_spread(stage)
            return list(self.playbook.on_enter(stage, self.slots, self.context))

        if stage is Stage.INTERPRET:
            from play.reading import template_reading

            question = self.slots.get("question", "")
            cards = list(self.context.get("cards") or [])
            theme = getattr(self.playbook, "theme", None)
            note = theme.reading_note if theme is not None else ""
            step = theme.one_step if theme is not None else ""
            unit = theme.item_noun if theme is not None else "张"
            existing = self.context.get("reading")
            if isinstance(existing, dict) and existing.get("overview"):
                return [
                    str(existing.get("overview") or ""),
                    *[str(x) for x in (existing.get("per_card") or [])],
                    str(existing.get("synthesis") or ""),
                    str(existing.get("one_step") or ""),
                ]
            try:
                reading = await self.reader.compose(
                    question,
                    cards,
                    dict(self.slots),
                    note=note,
                    one_step=step,
                    unit=unit,
                )
            except Exception as exc:  # noqa: BLE001 — 解读失败回落模板，避免抽签后卡死
                event = MetricEvent(
                    kind="violate",
                    stage=stage.value,
                    name="reading_compose_failed",
                    ok=False,
                    detail={"error": str(exc)},
                )
                self.metrics.append(event)
                try:
                    reading = template_reading(
                        question,
                        cards,
                        dict(self.slots),
                        note=note,
                        one_step=step,
                        unit=unit,
                    )
                except Exception as inner:  # noqa: BLE001
                    return [f"还不能解读：{inner}"]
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

    def _speak(self, text: str) -> str:
        theme = getattr(self.playbook, "theme", None)
        if theme is None:
            return text
        return theme.speak(text)

    def _apply_theme_context(self) -> None:
        theme = getattr(self.playbook, "theme", None)
        if theme is None:
            return
        self.context.update(
            {
                "play_id": theme.id,
                "play_title": theme.title,
                "pick_count": theme.pick_count,
                "item_noun": theme.item_noun,
                "wait_copies": list(theme.wait_copies),
                "stage_labels": dict(theme.stage_labels),
                "reveal_label": theme.reveal_label,
            }
        )

    def _ensure_spread(self, stage: Stage) -> None:
        if self.context.get("spread"):
            return
        theme = getattr(self.playbook, "theme", None)
        if theme is None:
            return
        args: dict[str, Any] = {
            "deck": [
                {"name": name, "meaning": meaning} for name, meaning in theme.deck
            ],
            "n": theme.spread_size,
        }
        seed = self.context.get("demo_seed")
        if seed is not None:
            args["seed"] = seed
        result = self.tools.call("shuffle_spread", args)
        event = MetricEvent(
            kind="tool_call",
            stage=stage.value,
            name="shuffle_spread",
            ok=result.ok,
            detail={"output": result.output, "error": result.error},
        )
        self.metrics.append(event)
        if result.ok:
            self.context["spread"] = result.output.get("spread") or []
            self.context["pick_count"] = theme.pick_count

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
