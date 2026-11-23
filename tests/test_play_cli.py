"""CLI 模块可导入，并对局入口能跑完一局。"""

from play.cli import main
from play.engine import Engine
from play.playbooks import DivinationPlaybook
from play.types import Stage


def test_cli_main_is_callable():
    assert callable(main)


def test_module_entry_happy_path_matches_playbook():
    engine = Engine(DivinationPlaybook())
    engine.start()
    engine.handle_user("我该不该换工作？")
    engine.handle_user("抽牌")
    engine.handle_user("嗯")
    done = engine.handle_user("结束")
    assert done.stage is Stage.DONE
