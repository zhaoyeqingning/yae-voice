"""把「首行转写 + 空行 + 回复」的模型字流拆开。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PrefixEvent:
    kind: str  # "user" | "assistant"
    text: str


class ReplyPrefixSplitter:
    """流式拆出首行转写；空行之后（或首行后的剩余）才是回复。"""

    def __init__(self) -> None:
        self._buffer = ""
        self._phase = "prefix"  # prefix | reply
        self._user_emitted = False

    def push(self, delta: str) -> list[PrefixEvent]:
        if not delta:
            return []
        self._buffer += delta
        return self._drain(final=False)

    def finish(self) -> list[PrefixEvent]:
        return self._drain(final=True)

    def _drain(self, *, final: bool) -> list[PrefixEvent]:
        events: list[PrefixEvent] = []
        if self._phase == "prefix":
            events.extend(self._drain_prefix(final=final))
        if self._phase == "reply" and self._buffer:
            events.append(PrefixEvent("assistant", self._buffer))
            self._buffer = ""
        return events

    def _drain_prefix(self, *, final: bool) -> list[PrefixEvent]:
        events: list[PrefixEvent] = []
        if "\n\n" in self._buffer:
            head, _, rest = self._buffer.partition("\n\n")
            line = head.split("\n", 1)[0].strip()
            if line and not self._user_emitted:
                events.append(PrefixEvent("user", line))
                self._user_emitted = True
            self._buffer = rest
            self._phase = "reply"
            return events
        if final:
            if "\n" in self._buffer:
                line, _, rest = self._buffer.partition("\n")
                text = line.strip()
                if text and not self._user_emitted:
                    events.append(PrefixEvent("user", text))
                    self._user_emitted = True
                self._buffer = rest.lstrip("\n")
                self._phase = "reply"
            else:
                # 没有换行：整段当回复，转写留空
                self._phase = "reply"
            return events
        return events
