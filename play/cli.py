"""文本对局：python -m play.cli"""

from __future__ import annotations

import json
from pathlib import Path

from play.engine import Engine
from play.playbooks import DivinationPlaybook


def main() -> None:
    engine = Engine(DivinationPlaybook())
    log_path = Path("runs/play_turns.jsonl")
    log_path.parent.mkdir(parents=True, exist_ok=True)

    def emit(turn) -> None:
        for line in turn.assistant_texts:
            print(f"主持: {line}")
        print(f"[{turn.stage.value}] slots={turn.slots}")
        record = {
            "stage": turn.stage.value,
            "slots": turn.slots,
            "context": {
                "cards": turn.context.get("cards"),
            },
            "assistant_texts": turn.assistant_texts,
            "metrics": [
                {
                    "kind": m.kind,
                    "stage": m.stage,
                    "name": m.name,
                    "ok": m.ok,
                }
                for m in turn.metrics
            ],
            "done": turn.done,
        }
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    print("占卜编排 CLI。空行回车开始；输入 quit 退出。")
    turn = engine.start()
    emit(turn)
    while True:
        try:
            user = input("你: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if user.lower() in {"quit", "exit", "q"}:
            break
        turn = engine.handle_user(user)
        emit(turn)
        if turn.done:
            break
    print(f"指标事件数={len(engine.metrics)}，明细已追加 {log_path}")


if __name__ == "__main__":
    main()
