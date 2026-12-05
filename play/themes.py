"""三种仪式的换皮：阶段相同，口吻、器物和解读收束不同。"""

from __future__ import annotations

from dataclasses import dataclass

from play.intake import INTAKE_SYSTEM

TAROT_DECK: tuple[tuple[str, str], ...] = (
    ("愚者", "起程与未知"),
    ("魔术师", "意愿化为行动"),
    ("女祭司", "内在与直觉"),
    ("女皇", "滋养与丰盛"),
    ("皇帝", "秩序与边界"),
    ("恋人", "选择与联结"),
    ("战车", "推进与意志"),
    ("力量", "温柔的勇气"),
    ("隐者", "独处与明灯"),
    ("命运之轮", "转机与周期"),
    ("正义", "澄清与衡量"),
    ("星星", "希望与校准"),
)

_GENERIC_PROBES = {
    "这事更偏感情，还是工作，还是你自己的状态？": "probe_domain",
    "眼下具体卡在哪？": "probe_situation",
    "你最想先看清的是哪一点？": "probe_want",
    # 旧兜底句仍可映射；槽齐确认轮用 intake._CONFIRM_PROBES，不再压成同一句
    "还有一句没说完的吗？": "probe_more",
}


@dataclass(frozen=True)
class RitualTheme:
    id: str
    playbook_name: str
    title: str
    disclaimer: str
    opening: str
    probe_domain: str
    probe_situation: str
    probe_want: str
    probe_more: str
    intake_extra: str
    draw_invite: str
    not_yet: str
    bad_pick: str
    reveal_label: str
    item_noun: str
    spread_size: int
    pick_count: int
    deck: tuple[tuple[str, str], ...]
    wait_copies: tuple[str, ...]
    stage_labels: dict[str, str]
    reading_note: str
    one_step: str

    def speak(self, text: str) -> str:
        key = (text or "").strip()
        attr = _GENERIC_PROBES.get(key)
        if not attr:
            return text
        themed = getattr(self, attr) or ""
        return themed or text

    @property
    def intake_system(self) -> str:
        extra = (self.intake_extra or "").strip()
        if not extra:
            return INTAKE_SYSTEM
        return INTAKE_SYSTEM + extra


TAROT = RitualTheme(
    id="tarot",
    playbook_name="divination",
    title="塔罗",
    disclaimer="我陪你慢慢看。先说说心里的事，再一起抽三张牌，听完解读，带走今天能做的一小步。",
    opening="今天想看什么，用一句话说给我就好。",
    probe_domain="这事更偏感情，还是工作，还是你自己的状态？",
    probe_situation="眼下具体卡在哪？",
    probe_want="你最想先看清的是哪一点？",
    probe_more="还有一句没说完的吗？",
    intake_extra="",
    draw_invite="可以抽了。背面朝上，点三张你想翻的。",
    not_yet="牌阵还未打开。",
    bad_pick="点满三张再翻。",
    reveal_label="翻开这三张",
    item_noun="张",
    spread_size=12,
    pick_count=3,
    deck=TAROT_DECK,
    wait_copies=("洗牌中…", "展牌中…"),
    stage_labels={
        "gather": "采集",
        "draw": "抽牌",
        "interpret": "解读",
        "close": "收束",
    },
    reading_note="先逐张讲，再写成串联和一步。一步是今天能做的一件小事。",
    one_step="今天写下你最怕失去与最想得到的各一件，只写三分钟。",
)

STICK = RitualTheme(
    id="stick",
    playbook_name="stick",
    title="求签",
    disclaimer="我在签筒前陪你。先把心事说清楚，再摇一支签，听完解签，带走今天能试的一小步。",
    opening="心里那件事，轻轻说一句就好。",
    probe_domain="这支签要看的，更偏感情、工作，还是你自己？",
    probe_situation="眼前具体卡在哪一步？",
    probe_want="你最想让这支签照见的是哪一点？",
    probe_more="还有一句想补上的吗？",
    intake_extra="你在庙里替人解签，口吻慢一点。问的是眼前这件事，不讲神迹。",
    draw_invite="可以抽了。点一下签筒，摇出一支。",
    not_yet="签还没抽出。",
    bad_pick="先摇出一支签。",
    reveal_label="抽出这支",
    item_noun="支",
    spread_size=8,
    pick_count=1,
    deck=(
        ("上上 · 风行", "顺势走一小步，不必一次走完"),
        ("上 · 守灯", "已经有的那点光，先别吹灭"),
        ("中上 · 待潮", "时机还在涨，今天只准备，不硬推"),
        ("中 · 问己", "答案在你已经知道的那一半里"),
        ("中 · 分界", "先把能答应和不能答应的分开"),
        ("中下 · 缓行", "今晚放慢，明天再看同一件事"),
        ("下 · 收手", "这一步先停，把力气留给明天"),
        ("下下 · 回看", "先承认怕什么，再决定动不动"),
    ),
    wait_copies=("摇签中…", "落签中…"),
    stage_labels={
        "gather": "问询",
        "draw": "摇签",
        "interpret": "解签",
        "close": "收束",
    },
    reading_note="这一次只有一支签。先讲签文，再写成串联和一步。一步是今天能做的一件小事。",
    one_step="今天把签文里你愿意试的那半句，做成一件小事。",
)

DREAM = RitualTheme(
    id="dream",
    playbook_name="dream",
    title="梦境",
    disclaimer="我陪你看看梦。先说说还记得的画面，再点几件物象，听完讲述，带走今晚能做的一小步。",
    opening="昨夜还留着的画面，说一个就好。",
    probe_domain="这个梦更沾感情、工作，还是你自己的状态？",
    probe_situation="梦里最清楚的画面是什么？",
    probe_want="醒来后你最想看清的是哪一点？",
    probe_more="还有一个画面没说完吗？",
    intake_extra="你陪对方看今夜的梦，口吻轻。问梦里的画面和醒来后的心情，不分析病。",
    draw_invite="可以选了。梦里的东西摊在这儿，点三个。",
    not_yet="物象还没点开。",
    bad_pick="点满三个再看。",
    reveal_label="看这几个",
    item_noun="个",
    spread_size=8,
    pick_count=3,
    deck=(
        ("门", "有个入口还没推开"),
        ("水", "情绪在涨，先别往下沉"),
        ("灯", "还有一小处是亮的"),
        ("路", "方向比速度重要"),
        ("钥匙", "你已经拿着能用的那一把"),
        ("雾", "看不清的部分可以先放着"),
        ("桥", "两边都还在，缺的是迈步"),
        ("月", "今夜先照见，不必立刻决定"),
        ("窗", "有个视角还没换"),
        ("船", "让事情自己漂一会儿"),
    ),
    wait_copies=("入梦中…", "摊开中…"),
    stage_labels={
        "gather": "问询",
        "draw": "点选",
        "interpret": "讲述",
        "close": "收束",
    },
    reading_note="先逐个讲这些梦中物象，再写成串联。一步是今晚睡前能做的一件小事。",
    one_step="今晚睡前只写下梦里最亮的一个画面，不超过两行。",
)


def theme_for(play: str) -> RitualTheme:
    key = (play or "").strip().lower()
    if key in {"stick", "qiuqian", "lot"}:
        return STICK
    if key in {"dream", "meng"}:
        return DREAM
    return TAROT
