"""采集期多轮问询：LLM 主路径填槽追问，模板回落；代码硬门禁齐槽/轮次。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from play.voice import VOICE_RULES
from ports import Llm

MIN_INTAKE_PROBES = 2
MAX_INTAKE_PROBES = 3
MAX_HISTORY = 6

_READY_WORDS = ("就这样", "可以抽", "抽吧", "开始吧", "够了", "不用问了", "直接抽")
_DOMAIN_WORK = ("工作", "离职", "跳槽", "辞职", "上班", "老板", "同事", "面试", "事业", "职场")
_DOMAIN_LOVE = ("感情", "恋爱", "分手", "复合", "喜欢", "暗恋", "婚姻", "伴侣", "前任", "对象")
_DOMAIN_SELF = ("自己", "焦虑", "状态", "情绪", "内耗", "意义", "成长", "迷茫")
_DOMAIN_DECISION = ("该不该", "选择", "还是", "二选一", "决定", "要不要")

INTAKE_SYSTEM = (
    "你在给熟人看牌，开场闲聊，简体中文。"
    + VOICE_RULES
    + "至少聊两轮，摸清领域、现状、真正想问的那一点，再抽牌。"
    "SAY 只写给对方听的话：一两句，先接住刚说的，再只问一个缺口。不要菜单式选择题。"
    "一次别问两件。不剧透牌。不做医疗法律结论。焦点在对方自己能做的一侧。"
    "对方说就这样或抽吧时 READY=yes；否则前两轮 READY=no。"
    "MOOD 一行只给自己看，不上屏。"
    "严格按行输出，空着写 - ：\n"
    "READY: yes|no\n"
    "DOMAIN: ...\n"
    "SITUATION: ...\n"
    "WANT: ...\n"
    "CONSTRAINT: ...\n"
    "MOOD: ...\n"
    "SAY: （READY=yes 时可写 -）"
)


@dataclass(frozen=True)
class IntakeTurn:
    slot_updates: dict[str, str]
    assistant_text: str
    ready: bool
    probes_delta: int = 0
    violate: str = ""


class IntakeGuide(Protocol):
    async def turn(
        self,
        user_text: str,
        slots: dict[str, str],
        *,
        probes_used: int,
        history: list[dict[str, str]],
    ) -> IntakeTurn: ...


def _get(slots: dict[str, str], key: str) -> str:
    return (slots.get(key) or "").strip()


def slots_complete(slots: dict[str, str]) -> bool:
    return bool(_get(slots, "domain") and _get(slots, "situation") and _get(slots, "want"))


def compose_raw_question(slots: dict[str, str]) -> str:
    want = _get(slots, "want")
    if want:
        return want
    situation = _get(slots, "situation")
    domain = _get(slots, "domain")
    seed = _get(slots, "seed")
    if situation and domain:
        return f"关于{domain}：{situation}"
    if situation:
        return situation
    if seed:
        return seed
    return "我需要看清当下最该面对的是什么？"


def wants_ready(text: str) -> bool:
    t = (text or "").strip()
    return any(w in t for w in _READY_WORDS)


def infer_domain(text: str) -> str:
    if any(w in text for w in _DOMAIN_WORK):
        return "工作"
    if any(w in text for w in _DOMAIN_LOVE):
        return "感情"
    if any(w in text for w in _DOMAIN_DECISION):
        return "决策"
    if any(w in text for w in _DOMAIN_SELF):
        return "自我"
    return ""


# 槽齐后的强制确认轮：轮换，避免连打同一句「还有一句…」
_CONFIRM_PROBES = (
    "就按这句成问，可以抽了吗？",
    "还想补一句，还是够了？",
    "先这样抽，还是再补一句？",
)


def next_probe_question(
    slots: dict[str, str],
    *,
    probes_used: int = 0,
    last_assistant: str = "",
) -> str:
    if not _get(slots, "domain"):
        return "这事更偏感情，还是工作，还是你自己的状态？"
    if not _get(slots, "situation"):
        return "眼下具体卡在哪？"
    if not _get(slots, "want"):
        return "你最想先看清的是哪一点？"
    pick = _CONFIRM_PROBES[probes_used % len(_CONFIRM_PROBES)]
    last = (last_assistant or "").strip()
    if last and pick == last:
        pick = _CONFIRM_PROBES[(probes_used + 1) % len(_CONFIRM_PROBES)]
    return pick


def looks_like_blocked(text: str) -> str:
    medical = ("确诊", "吃药", "自杀", "抑郁用药", "看病", "手术")
    legal = ("起诉", "律师", "判刑", "官司")
    lower = text.lower()
    if any(w in text for w in medical) or "diagnose" in lower:
        return "这一点我陪不太动；我们改聊你今天能照顾自己的一小步，好吗？"
    if any(w in text for w in legal):
        return "这个结论我不适合给；说说你自己这一侧最难决定的是什么吧。"
    return ""


def force_ready_slots(slots: dict[str, str], text: str = "") -> dict[str, str]:
    """代码门禁：补齐缺槽并写出 raw_question。"""
    merged = {k: v for k, v in slots.items() if (v or "").strip()}
    updates: dict[str, str] = {}
    if not _get(merged, "domain"):
        updates["domain"] = infer_domain(_get(merged, "seed") or text) or "自我"
        merged["domain"] = updates["domain"]
    if not _get(merged, "situation"):
        updates["situation"] = _get(merged, "seed") or text or "当下有件事想看清"
        merged["situation"] = updates["situation"]
    if not _get(merged, "want"):
        updates["want"] = compose_raw_question(merged)
        merged["want"] = updates["want"]
    updates["raw_question"] = compose_raw_question(merged)
    return updates


def _force_ready(merged: dict[str, str], updates: dict[str, str], text: str) -> IntakeTurn:
    forced = force_ready_slots({**merged, **updates}, text)
    updates.update(forced)
    return IntakeTurn(slot_updates=updates, assistant_text="", ready=True)


def _continue_probe(
    merged: dict[str, str],
    updates: dict[str, str],
    *,
    probes_used: int = 0,
) -> IntakeTurn:
    probe = next_probe_question(merged, probes_used=probes_used)
    return IntakeTurn(
        slot_updates=updates,
        assistant_text=probe,
        ready=False,
        probes_delta=1 if probe else 0,
    )


def process_intake(
    user_text: str,
    slots: dict[str, str],
    *,
    probes_used: int,
) -> IntakeTurn:
    """模板路径：规则填槽（测例与无 LLM 时使用）。"""
    text = (user_text or "").strip()
    if not text:
        return IntakeTurn(
            slot_updates={},
            assistant_text="我在。今天心里挂着的，用一句话丢给我就好。",
            ready=False,
        )

    blocked = looks_like_blocked(text)
    if blocked:
        return IntakeTurn(
            slot_updates={},
            assistant_text=blocked,
            ready=False,
            violate="gather_blocked_topic",
        )

    updates: dict[str, str] = {}
    merged = {k: v for k, v in slots.items() if (v or "").strip()}

    if not _get(merged, "seed"):
        updates["seed"] = text
        merged["seed"] = text

    if wants_ready(text):
        return _force_ready(merged, updates, text)

    has_domain = bool(_get(merged, "domain"))
    has_situation = bool(_get(merged, "situation"))
    has_want = bool(_get(merged, "want"))

    if not has_domain:
        domain = infer_domain(text)
        if not domain:
            for label in ("感情", "工作", "自我", "决策"):
                if label in text:
                    domain = label
                    break
        if not domain and len(text) <= 8 and probes_used > 0:
            domain = text[:8]
        if domain:
            updates["domain"] = domain
            merged["domain"] = domain
            has_domain = True
        if has_domain and not has_situation and len(text) >= 6:
            updates["situation"] = text
            merged["situation"] = text
            has_situation = True
            if ("？" in text or "吗" in text or "该不该" in text) and not has_want:
                updates["want"] = text
                merged["want"] = text
                has_want = True

    elif not has_situation:
        if len(text) >= 2:
            updates["situation"] = text
            merged["situation"] = text
            has_situation = True

    elif not has_want:
        updates["want"] = text
        merged["want"] = text
        has_want = True

    if probes_used >= MAX_INTAKE_PROBES:
        return _force_ready(merged, updates, text)

    # 未满最少追问轮次：即使槽齐也继续聊一轮
    if probes_used < MIN_INTAKE_PROBES:
        return _continue_probe(merged, updates, probes_used=probes_used)

    if slots_complete(merged):
        updates["raw_question"] = compose_raw_question(merged)
        return IntakeTurn(slot_updates=updates, assistant_text="", ready=True)

    return _continue_probe(merged, updates, probes_used=probes_used)


def is_chitchat(text: str, slots: dict[str, str]) -> bool:
    if _get(slots, "seed") or _get(slots, "domain"):
        return False
    greetings = ("你好", "在吗", "嗨", "hello", "hi", "天气")
    lower = text.lower()
    if len(text) <= 4 and any(g in lower for g in greetings):
        return True
    return any(g == text.strip() for g in ("你好", "在吗", "嗨"))


def parse_intake_protocol(blob: str) -> dict[str, str]:
    """解析 READY/DOMAIN/.../SAY 行协议；MOOD 可解析但不展示。"""
    out: dict[str, str] = {}
    for raw in (blob or "").splitlines():
        line = raw.strip()
        if not line or ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip().upper()
        val = val.strip()
        if key in {"READY", "DOMAIN", "SITUATION", "WANT", "CONSTRAINT", "SAY", "MOOD"}:
            out[key] = val
    return out


def _dash_to_empty(value: str) -> str:
    v = (value or "").strip()
    if v in {"", "-", "—", "无"}:
        return ""
    return v


def apply_protocol_to_turn(
    parsed: dict[str, str],
    slots: dict[str, str],
    user_text: str,
    *,
    probes_used: int,
) -> IntakeTurn:
    """把协议解析结果收成 IntakeTurn，并施加代码门禁。"""
    updates: dict[str, str] = {}
    merged = {k: v for k, v in slots.items() if (v or "").strip()}
    text = (user_text or "").strip()
    if not _get(merged, "seed") and text:
        updates["seed"] = text
        merged["seed"] = text

    for slot_key, proto_key in (
        ("domain", "DOMAIN"),
        ("situation", "SITUATION"),
        ("want", "WANT"),
        ("constraint", "CONSTRAINT"),
    ):
        val = _dash_to_empty(parsed.get(proto_key, ""))
        if val:
            updates[slot_key] = val
            merged[slot_key] = val

    say = _dash_to_empty(parsed.get("SAY", ""))
    ready_flag = (parsed.get("READY") or "").strip().lower() in {"yes", "y", "true", "1"}

    if probes_used >= MAX_INTAKE_PROBES:
        return _force_ready(merged, updates, text)

    # 未满最少轮次：压住 READY
    if probes_used < MIN_INTAKE_PROBES:
        if not say:
            say = next_probe_question(merged, probes_used=probes_used)
        elif slots_complete(merged):
            # 槽齐仍被强制追问时，禁止与确认池撞成连打同一句
            confirm = next_probe_question(merged, probes_used=probes_used, last_assistant=say)
            if say.strip() == confirm.strip() or say.strip() in {
                "还有一句没说完的吗？",
                "还有一句想补上的吗？",
                "还有一个画面没说完吗？",
            }:
                say = confirm
        return IntakeTurn(
            slot_updates=updates,
            assistant_text=say,
            ready=False,
            probes_delta=1,
        )

    if ready_flag or slots_complete(merged):
        forced = force_ready_slots({**merged, **updates}, text)
        updates.update(forced)
        return IntakeTurn(slot_updates=updates, assistant_text="", ready=True)

    if not say:
        say = next_probe_question(merged, probes_used=probes_used) or "还能再具体一点吗？"
    return IntakeTurn(
        slot_updates=updates,
        assistant_text=say,
        ready=False,
        probes_delta=1,
    )


def build_intake_user_prompt(
    user_text: str,
    slots: dict[str, str],
    *,
    probes_used: int,
    history: list[dict[str, str]],
) -> str:
    lines = [
        f"已追问轮次：{probes_used}/{MAX_INTAKE_PROBES}（至少 {MIN_INTAKE_PROBES} 轮再成问）",
        "当前槽位：",
        f"- domain: {_get(slots, 'domain') or '-'}",
        f"- situation: {_get(slots, 'situation') or '-'}",
        f"- want: {_get(slots, 'want') or '-'}",
        f"- constraint: {_get(slots, 'constraint') or '-'}",
        f"- seed: {_get(slots, 'seed') or '-'}",
    ]
    if history:
        lines.append("最近对话：")
        for item in history[-MAX_HISTORY:]:
            role = item.get("role", "user")
            lines.append(f"- {role}: {item.get('text', '')}")
    lines.append(f"本轮用户：{user_text.strip()}")
    lines.append("请输出协议行；SAY 要口语、接情绪。")
    return "\n".join(lines)


class TemplateIntakeGuide:
    async def turn(
        self,
        user_text: str,
        slots: dict[str, str],
        *,
        probes_used: int,
        history: list[dict[str, str]],
    ) -> IntakeTurn:
        _ = history
        return process_intake(user_text, slots, probes_used=probes_used)


class LlmIntakeGuide:
    def __init__(self, llm: Llm, system_prompt: str | None = None) -> None:
        self.llm = llm
        self.system_prompt = system_prompt or INTAKE_SYSTEM
        self._fallback = TemplateIntakeGuide()

    async def turn(
        self,
        user_text: str,
        slots: dict[str, str],
        *,
        probes_used: int,
        history: list[dict[str, str]],
    ) -> IntakeTurn:
        text = (user_text or "").strip()
        if not text:
            return await self._fallback.turn(
                text, slots, probes_used=probes_used, history=history
            )
        blocked = looks_like_blocked(text)
        if blocked:
            return IntakeTurn(
                slot_updates={},
                assistant_text=blocked,
                ready=False,
                violate="gather_blocked_topic",
            )
        prompt = build_intake_user_prompt(
            text, slots, probes_used=probes_used, history=history
        )
        parts: list[str] = []
        try:
            async for delta in self.llm.stream(
                [],
                prompt,
                system_prompt=self.system_prompt,
            ):
                parts.append(delta)
        except Exception:
            return await self._fallback.turn(
                text, slots, probes_used=probes_used, history=history
            )
        blob = "".join(parts).strip()
        parsed = parse_intake_protocol(blob)
        if "READY" not in parsed and "SAY" not in parsed:
            return await self._fallback.turn(
                text, slots, probes_used=probes_used, history=history
            )
        return apply_protocol_to_turn(
            parsed, slots, text, probes_used=probes_used
        )
