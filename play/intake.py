"""采集期多轮问询：填 domain / situation / want，齐槽或达上限后成问。"""

from __future__ import annotations

from dataclasses import dataclass

MAX_INTAKE_PROBES = 3

_READY_WORDS = ("就这样", "可以抽", "抽吧", "开始吧", "够了", "不用问了", "直接抽")
_DOMAIN_WORK = ("工作", "离职", "跳槽", "辞职", "上班", "老板", "同事", "面试", "事业", "职场")
_DOMAIN_LOVE = ("感情", "恋爱", "分手", "复合", "喜欢", "暗恋", "婚姻", "伴侣", "前任", "对象")
_DOMAIN_SELF = ("自己", "焦虑", "状态", "情绪", "内耗", "意义", "成长", "迷茫")
_DOMAIN_DECISION = ("该不该", "选择", "还是", "二选一", "决定", "要不要")


@dataclass(frozen=True)
class IntakeTurn:
    slot_updates: dict[str, str]
    assistant_text: str
    ready: bool
    probes_delta: int = 0
    violate: str = ""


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


def next_probe_question(slots: dict[str, str]) -> str:
    if not _get(slots, "domain"):
        return "今天更想看感情、工作，还是自己这件事？"
    if not _get(slots, "situation"):
        return "目前卡在哪一步？有没有必须在某天前决定的事？"
    if not _get(slots, "want"):
        return "抽牌前，你最想弄清楚的是哪一点？"
    return ""


def _looks_like_blocked(text: str) -> str:
    medical = ("确诊", "吃药", "自杀", "抑郁用药", "看病", "手术")
    legal = ("起诉", "律师", "判刑", "官司")
    lower = text.lower()
    if any(w in text for w in medical) or "diagnose" in lower:
        return "医疗议题我帮不了判断；我们可以改问你今天能照顾自己的一小步是什么。"
    if any(w in text for w in legal):
        return "法律结论不在这里给；可以说说你自己这一侧最难决定的是什么。"
    return ""


def _force_ready(merged: dict[str, str], updates: dict[str, str], text: str) -> IntakeTurn:
    if not _get(merged, "domain"):
        updates["domain"] = infer_domain(_get(merged, "seed") or text) or "自我"
        merged["domain"] = updates["domain"]
    if not _get(merged, "situation"):
        updates["situation"] = _get(merged, "seed") or text
        merged["situation"] = updates["situation"]
    if not _get(merged, "want"):
        updates["want"] = compose_raw_question(merged)
        merged["want"] = updates["want"]
    updates["raw_question"] = compose_raw_question(merged)
    return IntakeTurn(slot_updates=updates, assistant_text="", ready=True)


def process_intake(
    user_text: str,
    slots: dict[str, str],
    *,
    probes_used: int,
) -> IntakeTurn:
    """处理采集期一轮用户输入。"""
    text = (user_text or "").strip()
    if not text:
        return IntakeTurn(
            slot_updates={},
            assistant_text="我在听。先用一句话说今天想问的事。",
            ready=False,
        )

    blocked = _looks_like_blocked(text)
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
        # 首句带领域关键词时，整句也作现状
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

    if slots_complete(merged):
        updates["raw_question"] = compose_raw_question(merged)
        return IntakeTurn(slot_updates=updates, assistant_text="", ready=True)

    if probes_used >= MAX_INTAKE_PROBES:
        return _force_ready(merged, updates, text)

    probe = next_probe_question(merged)
    return IntakeTurn(
        slot_updates=updates,
        assistant_text=probe,
        ready=False,
        probes_delta=1 if probe else 0,
    )


def is_chitchat(text: str, slots: dict[str, str]) -> bool:
    if _get(slots, "seed") or _get(slots, "domain"):
        return False
    greetings = ("你好", "在吗", "嗨", "hello", "hi", "天气")
    lower = text.lower()
    if len(text) <= 4 and any(g in lower for g in greetings):
        return True
    return any(g == text.strip() for g in ("你好", "在吗", "嗨"))
