"""文本对局：python -m play.cli"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from play.engine import Engine
from play.playbooks import DivinationPlaybook
from play.reading import LlmReader, ReadingProvider, TemplateReader


async def _build_engine() -> Engine:
    use_llm = os.getenv("YAE_PLAY_LLM", "").strip().lower() in {"1", "true", "yes"}
    reader: ReadingProvider = TemplateReader()
    if use_llm:
        from live_smoke import resolve_model
        from providers.config import load_settings
        from providers.openlux_llm import OpenluxLlm

        settings = load_settings()
        model = await resolve_model(
            settings.llm_base_url, settings.llm_api_key, settings.llm_model
        )
        llm = OpenluxLlm(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=model,
            enable_thinking=settings.llm_enable_thinking,
        )
        reader = LlmReader(llm)
        print(f"解读: LLM ({model})")
    else:
        print("解读: 模板（设 YAE_PLAY_LLM=1 可改走真实模型）")
    return Engine(DivinationPlaybook(), reader=reader)


async def _run() -> None:
    engine = await _build_engine()
    log_path = Path("runs/play_turns.jsonl")
    log_path.parent.mkdir(parents=True, exist_ok=True)

    def emit(turn) -> None:
        for line in turn.assistant_texts:
            print(f"主持: {line}")
        print(f"[{turn.stage.value}] slots={turn.slots}")
        record = {
            "stage": turn.stage.value,
            "slots": turn.slots,
            "context": {"cards": turn.context.get("cards")},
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

    print("占卜编排 CLI。输入 quit 退出。")
    turn = await engine.start()
    emit(turn)
    while True:
        try:
            user = input("你: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if user.lower() in {"quit", "exit", "q"}:
            break
        turn = await engine.handle_user(user)
        emit(turn)
        if turn.done:
            break
    print(f"指标事件数={len(engine.metrics)}，明细已追加 {log_path}")


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
