"""CLI 模块可导入，并对局入口能跑完一局。"""

import asyncio

from play.cli import main
from play.engine import Engine
from play.playbooks import DivinationPlaybook
from play.types import Stage


def test_cli_main_is_callable():
    assert callable(main)


def test_module_entry_happy_path_matches_playbook():
    async def scenario() -> None:
        engine = Engine(DivinationPlaybook())
        await engine.start()
        await engine.handle_user("我该不该换工作？")
        await engine.handle_user("在犹豫，下月要答复")
        if engine.stage is Stage.GATHER:
            await engine.handle_user("我想看清留下与离开要面对什么")
        assert engine.stage is Stage.DRAW
        await engine.handle_user("抽牌")
        assert engine.stage is Stage.INTERPRET
        await engine.handle_user("嗯")
        done = await engine.handle_user("结束")
        assert done.stage is Stage.DONE

    asyncio.run(scenario())
