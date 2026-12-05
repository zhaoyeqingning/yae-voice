import { startCapture } from "./voice.js";

const STAGE_ORDER = ["gather", "draw", "interpret", "close", "done"];

const HINT_COPY = {
  gather_without_question: "抽牌前需要先有一个问题。",
  gather_blocked_topic: "这个议题不适合在这里下判断。",
  interpret_before_draw: "还没到揭开的时候。",
  draw_without_question: "还没有问题。",
  reading_missing_context: "牌面或问题还不全。",
  coach_missing_raw: "还没有原话，无法成问。",
  bad_pick: "点数还没齐。",
};

const FIGURES = {
  tarot: `<svg viewBox="0 0 120 160" width="88" height="118"><circle cx="60" cy="28" r="6" fill="#e7b23a"/><path d="M60 18 L63 26 L60 24 L57 26 Z" fill="#f4d78a"/><circle cx="60" cy="52" r="18" fill="#f7efe2" stroke="#c4a574" stroke-width="1.5"/><circle cx="54" cy="50" r="1.6" fill="#3a3228"/><circle cx="66" cy="50" r="1.6" fill="#3a3228"/><path d="M55 57 Q60 61 65 57" fill="none" stroke="#3a3228" stroke-width="1.2" stroke-linecap="round"/><path d="M38 78 Q60 68 82 78 L88 132 Q60 142 32 132 Z" fill="#f3efe6" stroke="#c4a574" stroke-width="1.5"/><circle cx="60" cy="146" r="3" fill="#e7b23a"/></svg>`,
  stick: `<svg viewBox="0 0 120 160" width="88" height="118"><rect x="46" y="28" width="28" height="78" rx="8" fill="#efe4cf" stroke="#b08968" stroke-width="1.5"/><path d="M50 40 H70 M50 52 H70 M50 64 H70 M50 76 H70" stroke="#c4a574" stroke-width="1"/><ellipse cx="60" cy="112" rx="22" ry="8" fill="#d7c4a2"/><rect x="40" y="112" width="40" height="22" rx="6" fill="#8c6a4a"/></svg>`,
  dream: `<svg viewBox="0 0 120 160" width="88" height="118"><circle cx="60" cy="58" r="26" fill="#e7f2f6" stroke="#7aa0b2" stroke-width="1.5"/><path d="M70 46 a16 16 0 1 0 0 24 a12 12 0 1 1 0-24" fill="#1c2830"/><circle cx="48" cy="50" r="1.4" fill="#f4d78a"/><circle cx="62" cy="42" r="1" fill="#f4d78a"/><path d="M38 108 Q60 92 82 108 L86 140 Q60 148 34 140 Z" fill="#d5e4ea" stroke="#7aa0b2" stroke-width="1.5"/></svg>`,
};

const LEAD = {
  tarot: "今天想看什么，用一句话说给我就好。",
  stick: "心里那件事，轻轻说一句就好。",
  dream: "昨夜还留着的画面，说一个就好。",
};

const UI_COPY = {
  tarot: {
    gatherHint: "再聊一两句就可以抽；也可以直接说「抽吧」。",
    tableAria: "牌阵",
    kickers: { overview: "总览", cards: "逐条", synthesis: "串联", step: "一步" },
  },
  stick: {
    gatherHint: "再聊一两句就可以摇签；也可以直接说「抽吧」。",
    tableAria: "签阵",
    kickers: { overview: "总览", cards: "签文", synthesis: "串联", step: "一步" },
  },
  dream: {
    gatherHint: "再聊一两句就可以点选；也可以直接说「抽吧」。",
    tableAria: "物象",
    kickers: { overview: "总览", cards: "物象", synthesis: "串联", step: "一步" },
  },
};

const FLIP_MS = 560;
const GAP_MS = 320;
const BLOCK_MS = 420;
const DEMO_SEED = (() => {
  const params = new URLSearchParams(window.location.search);
  const raw = params.get("seed");
  if (raw == null || raw === "") return null;
  const n = Number(raw);
  return Number.isFinite(n) ? n : null;
})();

const els = {
  entryGate: document.getElementById("entry-gate"),
  riteMain: document.getElementById("rite-main"),
  entryPlays: [...document.querySelectorAll(".entry-play")],
  playTitle: document.getElementById("play-title"),
  lead: document.getElementById("lead"),
  btnHome: document.getElementById("btn-home"),
  stages: [...document.querySelectorAll(".stage-lamp")],
  questionWrap: document.getElementById("question-wrap"),
  questionLabel: document.getElementById("question-label"),
  questionPill: document.getElementById("question-pill"),
  focusHint: document.getElementById("focus-hint"),
  companion: document.getElementById("companion"),
  companionFigure: document.getElementById("companion-figure"),
  tale: document.getElementById("tale"),
  taleBubbles: document.getElementById("tale-bubbles"),
  gatherHint: document.getElementById("gather-hint"),
  hint: document.getElementById("hint"),
  toast: document.getElementById("toast"),
  table: document.getElementById("table"),
  spread: document.getElementById("spread"),
  pickProgress: document.getElementById("pick-progress"),
  tableRule: document.getElementById("table-rule"),
  waitVeil: document.getElementById("wait-veil"),
  waitCopy: document.getElementById("wait-copy"),
  stickRite: document.getElementById("stick-rite"),
  btnStickTube: document.getElementById("btn-stick-tube"),
  stickCue: document.getElementById("stick-cue"),
  stickDrawn: document.getElementById("stick-drawn"),
  stickDrawnName: document.getElementById("stick-drawn-name"),
  stickDrawnMeaning: document.getElementById("stick-drawn-meaning"),
  reading: document.getElementById("reading"),
  readingFocus: document.getElementById("reading-focus"),
  blockOverview: document.getElementById("block-overview"),
  blockCards: document.getElementById("block-cards"),
  blockSynthesis: document.getElementById("block-synthesis"),
  blockStep: document.getElementById("block-step"),
  readingOverview: document.getElementById("reading-overview"),
  readingCards: document.getElementById("reading-cards"),
  readingSynthesis: document.getElementById("reading-synthesis"),
  readingStep: document.getElementById("reading-step"),
  donePanel: document.getElementById("done-panel"),
  doneCopy: document.getElementById("done-copy"),
  gatherForm: document.getElementById("gather-form"),
  askForm: document.getElementById("ask-form"),
  actions: document.getElementById("actions"),
  input: document.getElementById("input"),
  askInput: document.getElementById("ask-input"),
  btnMic: document.getElementById("btn-mic"),
  btnCancelVoice: document.getElementById("btn-cancel-voice"),
  btnReveal: document.getElementById("btn-reveal"),
  btnCloseReading: document.getElementById("btn-close-reading"),
  btnEnd: document.getElementById("btn-end"),
  btnRestart: document.getElementById("btn-restart"),
  pickDock: document.getElementById("pick-dock"),
  voiceStatus: document.getElementById("voice-status"),
  dock: document.getElementById("dock"),
  confirmVeil: document.getElementById("confirm-veil"),
  confirmOk: document.getElementById("confirm-ok"),
  confirmCancel: document.getElementById("confirm-cancel"),
  confirmTitle: document.getElementById("confirm-title"),
};

let busy = false;
let revealToken = 0;
let lastStage = "gather";
let playId = "tarot";
let waitTimer = null;
let waitIndex = 0;
let waitRotation = ["洗牌中…", "展牌中…"];
let bubbles = [];
let picked = [];
let pickCount = 3;
let itemNoun = "张";
let stickSpreadSize = 8;
let canPick = false;
let awaitingClose = false;
let voicePhase = "";
let lastAsr = null;
let capture = null;
let currentAudio = null;
/** 仅麦克风这一轮的助手回复才走 TTS；文字输入不播 */
let speakReply = false;
let intakeProbes = 0;
let toastTimer = null;
let asrAvailable = false;
let asrNoteShown = false;
let lastOneStep = "";
let confirmResolver = null;
let confirmOpen = false;
let hasSessionProgress = false;
let homeLock = false;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function syncHomeBtn() {
  if (!els.btnHome) return;
  els.btnHome.disabled =
    busy ||
    homeLock ||
    voicePhase === "listen" ||
    voicePhase === "transcribe";
}

function setBusy(on) {
  busy = on;
  document.body.classList.toggle("is-busy", on);
  syncHomeBtn();
}

function showToast(message, ms = 4200) {
  if (!message) {
    els.toast.hidden = true;
    els.toast.textContent = "";
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = null;
    return;
  }
  els.toast.hidden = false;
  els.toast.textContent = message;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = null;
  if (ms > 0) {
    toastTimer = setTimeout(() => {
      els.toast.hidden = true;
    }, ms);
  }
}

function syncMicUi() {
  const gather = lastStage === "gather";
  if (!gather) return;
  els.input.placeholder = asrAvailable
    ? "说一句，按 Enter 送出"
    : "说一句，按 Enter 送出";
  if (voicePhase === "listen" || voicePhase === "transcribe") return;
  if (asrAvailable) {
    els.btnMic.disabled = false;
    els.btnMic.title = "点一次开始，再点一次直送";
    els.btnMic.setAttribute("aria-label", "语音直送");
  } else {
    els.btnMic.disabled = true;
    els.btnMic.title = "语音未就绪，请打字";
    els.btnMic.setAttribute("aria-label", "语音未就绪");
    if (!asrNoteShown) {
      asrNoteShown = true;
      showToast("语音入口未就绪，请打字送出", 0);
    }
  }
}

function applyAsrAvailability(data) {
  if (typeof data.asr_available === "boolean") {
    asrAvailable = data.asr_available;
  }
  syncMicUi();
}

function askConfirm(message) {
  return new Promise((resolve) => {
    if (!els.confirmVeil) {
      resolve(window.confirm(message));
      return;
    }
    // 频繁点击会叠多个 Promise：先作废上一次，避免永远挂起
    if (confirmResolver) {
      const prev = confirmResolver;
      confirmResolver = null;
      prev(false);
    }
    confirmResolver = resolve;
    confirmOpen = true;
    if (els.confirmTitle) els.confirmTitle.textContent = message;
    els.confirmVeil.hidden = false;
    syncHomeBtn();
  });
}

function settleConfirm(ok) {
  if (els.confirmVeil) els.confirmVeil.hidden = true;
  confirmOpen = false;
  const resolve = confirmResolver;
  confirmResolver = null;
  syncHomeBtn();
  if (resolve) resolve(Boolean(ok));
}

function clearVoiceForSwitch() {
  if (capture) {
    try {
      capture.cancel();
    } catch (_) {
      /* ignore */
    }
    capture = null;
  }
  if (voicePhase) setVoicePhase("");
  stopAudio();
}

function trackClient(name, detail) {
  fetch("/api/play/event", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, detail: detail || {}, play: playId, stage: lastStage }),
  }).catch(() => {});
}

function setVoicePhase(phase) {
  voicePhase = phase;
  document.body.classList.toggle("is-listening", phase === "listen");
  document.body.classList.toggle("is-transcribing", phase === "transcribe");
  els.btnMic.classList.toggle("is-live", phase === "listen");
  els.btnMic.setAttribute("aria-pressed", phase === "listen" ? "true" : "false");
  els.btnMic.setAttribute(
    "aria-label",
    phase === "listen" ? "结束并直送" : "语音直送"
  );
  els.btnCancelVoice.hidden = phase !== "listen";
  if (phase === "listen") {
    els.btnMic.disabled = false;
    els.voiceStatus.hidden = false;
    els.voiceStatus.textContent = "在听…再点一次直送";
  } else if (phase === "transcribe") {
    els.btnMic.disabled = true;
    els.voiceStatus.hidden = false;
    els.voiceStatus.textContent = "送出中…";
  } else {
    els.voiceStatus.hidden = true;
    els.voiceStatus.textContent = "";
    syncMicUi();
  }
}

function stopWaitRotation() {
  if (waitTimer) {
    clearInterval(waitTimer);
    waitTimer = null;
  }
  waitIndex = 0;
}

function showTable(on) {
  els.table.hidden = !on;
}

function setWaiting(on, copy) {
  els.table.classList.toggle("is-waiting", on);
  els.table.classList.toggle("is-shaking", on && playId === "stick");
  els.waitVeil.hidden = !on;
  stopWaitRotation();
  if (!on) return;
  const first = copy || waitRotation[0] || "洗牌中…";
  els.waitCopy.textContent = first;
  waitTimer = setInterval(() => {
    waitIndex = (waitIndex + 1) % waitRotation.length;
    els.waitCopy.textContent = waitRotation[waitIndex];
  }, 2400);
}

function setStages(current) {
  const mapped = current === "done" ? "close" : current;
  const idx = STAGE_ORDER.indexOf(mapped);
  els.stages.forEach((lamp) => {
    const key = lamp.dataset.stage;
    const lampIdx = STAGE_ORDER.indexOf(key);
    lamp.classList.toggle("is-active", key === mapped);
    lamp.classList.toggle("is-done", lampIdx >= 0 && lampIdx < idx);
  });
}

function setQuestionText(text) {
  const q = (text || "").trim();
  if (!q) {
    els.questionWrap.hidden = true;
    els.questionPill.textContent = "尚未写下问题";
    if (els.focusHint) {
      els.focusHint.hidden = true;
      els.focusHint.textContent = "";
    }
    return;
  }
  els.questionWrap.hidden = false;
  els.questionLabel.textContent = "你问的是";
  els.questionPill.textContent = q;
}

function showTale(on) {
  els.tale.hidden = !on;
  if (els.tale) els.tale.setAttribute("aria-hidden", on ? "false" : "true");
}

function renderTale() {
  els.taleBubbles.replaceChildren();
  bubbles.forEach((item) => {
    const node = document.createElement("p");
    node.className = `bubble ${item.role}${item.wait ? " is-wait" : ""}`;
    node.textContent = item.text;
    els.taleBubbles.appendChild(node);
  });
  els.taleBubbles.scrollTop = els.taleBubbles.scrollHeight;
}

function resetTale(lines) {
  bubbles = (lines || [])
    .filter(Boolean)
    .map((text) => ({ role: "assistant", text: String(text) }));
  renderTale();
  showTale(true);
}

function hideTale() {
  bubbles = [];
  renderTale();
  showTale(false);
}

function dropWaitBubble() {
  bubbles = bubbles.filter((item) => !item.wait);
}

function setHint(names) {
  const name = (names || [])[0];
  if (!name) {
    els.hint.hidden = true;
    els.hint.textContent = "";
    return;
  }
  els.hint.hidden = false;
  els.hint.textContent = HINT_COPY[name] || name;
}

function updatePickLabels() {
  if (playId === "stick") {
    els.pickProgress.hidden = true;
    els.pickDock.hidden = true;
    els.tableRule.hidden = true;
    if (els.stickCue) {
      els.stickCue.hidden = !(canPick && lastStage === "draw");
      els.stickCue.textContent = "点一下签筒，摇出一支";
    }
    return;
  }
  const copy = `已选 ${picked.length}/${pickCount}`;
  const full = picked.length >= pickCount && pickCount > 0;
  els.pickProgress.hidden = !canPick;
  els.pickProgress.textContent = copy;
  els.pickDock.hidden = !canPick;
  els.pickDock.textContent = copy;
  if (canPick) {
    els.tableRule.hidden = false;
    if (full) {
      els.tableRule.textContent =
        pickCount === 1 ? "已选满，点揭开" : "已选满，点翻开";
    } else if (pickCount === 1) {
      els.tableRule.textContent = "点一支再揭开";
    } else {
      els.tableRule.textContent = `点满 ${pickCount} ${itemNoun}再翻开`;
    }
  } else {
    els.tableRule.hidden = true;
  }
}

function resetStickUi() {
  if (!els.stickRite) return;
  els.stickRite.hidden = true;
  if (els.btnStickTube) {
    els.btnStickTube.classList.remove("is-shaking");
    els.btnStickTube.disabled = false;
    els.btnStickTube.hidden = false;
  }
  if (els.stickCue) els.stickCue.hidden = false;
  if (els.stickDrawn) els.stickDrawn.hidden = true;
  if (els.stickDrawnName) els.stickDrawnName.textContent = "—";
  if (els.stickDrawnMeaning) els.stickDrawnMeaning.textContent = "";
}

function clearSpread() {
  picked = [];
  canPick = false;
  awaitingClose = false;
  els.spread.classList.remove("is-close");
  els.spread.replaceChildren();
  resetStickUi();
  updatePickLabels();
}

function hideReading() {
  els.reading.hidden = true;
  els.blockOverview.hidden = true;
  els.blockCards.hidden = true;
  els.blockSynthesis.hidden = true;
  els.blockStep.hidden = true;
  els.readingCards.replaceChildren();
  if (els.readingOverview) els.readingOverview.textContent = "";
  if (els.readingSynthesis) els.readingSynthesis.textContent = "";
  if (els.readingStep) els.readingStep.textContent = "";
  if (els.readingFocus) {
    els.readingFocus.hidden = true;
    els.readingFocus.textContent = "";
  }
  if (els.waitCopy) els.waitCopy.textContent = waitRotation[0] || "洗牌中…";
}

function hideDonePanel() {
  if (!els.donePanel) return;
  els.donePanel.hidden = true;
  if (els.doneCopy) els.doneCopy.textContent = "想再看一次，点「再来一局」。";
}

function showDonePanel() {
  if (!els.donePanel) return;
  els.donePanel.hidden = false;
  if (els.doneCopy) {
    els.doneCopy.textContent = lastOneStep
      ? `带走这一步：${lastOneStep}`
      : "想再看一次，点「再来一局」。";
  }
}

function setLeadVisible(on) {
  if (!els.lead) return;
  els.lead.hidden = !on;
}

function syncLeadForGather() {
  // 开场只留气泡，避免与 lead 三重重复
  setLeadVisible(false);
  if (els.lead) els.lead.textContent = LEAD[playId] || LEAD.tarot;
}

function compactSpreadToRevealed() {
  els.spread.classList.add("is-close");
  els.spread.querySelectorAll(".token").forEach((node) => {
    if (!node.classList.contains("face-up")) {
      node.hidden = true;
      node.setAttribute("aria-hidden", "true");
    } else {
      node.classList.remove("is-dim");
    }
  });
}

function applySkin(data) {
  playId = data.play_id || playId || "tarot";
  document.body.dataset.play = playId;
  const title = data.play_title || "塔罗";
  if (els.playTitle) els.playTitle.textContent = title;
  document.title = `仪式 · ${title}`;
  if (els.lead) els.lead.textContent = LEAD[playId] || LEAD.tarot;
  const labels = data.stage_labels || {};
  els.stages.forEach((lamp) => {
    const key = lamp.dataset.stage;
    if (labels[key]) lamp.textContent = labels[key];
  });
  if (Array.isArray(data.wait_copies) && data.wait_copies.length) {
    waitRotation = data.wait_copies;
  }
  if (data.reveal_label) els.btnReveal.textContent = data.reveal_label;
  if (data.pick_count) pickCount = data.pick_count;
  if (data.item_noun) itemNoun = data.item_noun;
  if (els.companionFigure) {
    els.companionFigure.innerHTML = FIGURES[playId] || FIGURES.tarot;
  }
  const copy = UI_COPY[playId] || UI_COPY.tarot;
  if (els.gatherHint) els.gatherHint.textContent = copy.gatherHint;
  if (els.table) els.table.setAttribute("aria-label", copy.tableAria);
  document.querySelectorAll("[data-kicker]").forEach((node) => {
    const key = node.getAttribute("data-kicker");
    if (key && copy.kickers[key]) node.textContent = copy.kickers[key];
  });
}

function setCompanion(on) {
  els.companion.hidden = !on;
  els.companion.classList.toggle("is-side", on && ["draw", "interpret", "close"].includes(lastStage));
  const board = document.querySelector(".stage-board");
  if (board) board.classList.toggle("is-solo", !on);
}

function setDock(stageName, done) {
  const gather = stageName === "gather";
  const close = stageName === "close";
  const finished = stageName === "done" || done;
  const picking = stageName === "draw" && canPick && !finished;
  const readingHold = stageName === "interpret" && awaitingClose;

  els.gatherForm.hidden = !gather;
  els.askForm.hidden = !(close && !finished);
  els.btnEnd.hidden = !(close && !finished);
  els.btnRestart.hidden = !finished;
  // 求签：点签筒即摇出，不走「抽出这支」
  els.btnReveal.hidden = !(
    picking &&
    playId !== "stick" &&
    picked.length === pickCount
  );
  els.btnCloseReading.hidden = !readingHold;
  els.actions.hidden = !(
    close ||
    finished ||
    !els.btnReveal.hidden ||
    !els.btnCloseReading.hidden
  );
  els.dock.classList.toggle("dock-draw", picking || readingHold);
  if (els.gatherHint) els.gatherHint.hidden = true;
  if (gather) syncMicUi();
  else if (voicePhase !== "listen" && voicePhase !== "transcribe") {
    els.btnMic.disabled = true;
  }
  updatePickLabels();
}

function stopAudio() {
  if (currentAudio) {
    currentAudio.pause();
    currentAudio = null;
  }
}

function playCachedIntro(play) {
  const id = play || playId || "tarot";
  stopAudio();
  const audio = new Audio(`/static/rite/audio/intro-${id}.wav?v=1`);
  currentAudio = audio;
  audio.play().catch(() => {
    /* 预存入场音缺失时静默跳过，不现场合成 */
  });
}

async function speakLines(lines) {
  // 入场用预存 wav；会话内仅麦克风回合才现场 TTS
  if (!speakReply || lastStage !== "gather") return;
  const text = (lines || []).filter(Boolean).join(" ").trim();
  if (!text) return;
  try {
    const response = await fetch("/api/play/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, play: playId }),
    });
    if (!response.ok) return;
    const data = await response.json();
    if (!data.tts_b64) return;
    stopAudio();
    currentAudio = new Audio(`data:audio/wav;base64,${data.tts_b64}`);
    currentAudio.play().catch(() => {});
  } catch (_) {
    /* 朗读失败不挡主流程 */
  }
}

function noteLatency(data) {
  if (typeof data.asr_ms === "number") {
    lastAsr = data.asr_ms;
  }
}

async function post(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const err = new Error(data.error || "请求失败");
    err.data = data;
    err.status = response.status;
    throw err;
  }
  return data;
}

async function fetchPlayState() {
  const response = await fetch("/api/play/state");
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || "状态同步失败");
  }
  return data;
}

/** 请求失败后按服务端真实阶段把界面拉回来，避免「前端还在抽、后端已解读」 */
async function hydrateFromData(data, { revealIfReady = true } = {}) {
  if (!data || !data.stage) return false;
  applySkin(data);
  applyMeta(data);
  applyAsrAvailability(data);
  noteLatency(data);
  if (data.display_question || data.intake_probes > 0) hasSessionProgress = true;

  if (data.cards?.length && data.reading) {
    if (revealIfReady) {
      revealToken += 1;
      const token = revealToken;
      await revealRitual(data, token);
    }
    return true;
  }

  if (data.can_draw || (data.stage === "draw" && !data.cards?.length)) {
    // 服务端仍在抽签：重建牌阵/签筒
    const size =
      data.spread_size ||
      (playId === "stick" ? stickSpreadSize : playId === "dream" ? 8 : 12);
    showSpread({ ...data, spread_size: size || data.spread_size });
    return true;
  }

  if (data.stage === "gather") {
    setWaiting(false);
    showTable(false);
    hideReading();
    clearSpread();
    setStages("gather");
    lastStage = "gather";
    setCompanion(true);
    syncLeadForGather();
    setDock("gather", false);
    return true;
  }

  if (data.stage === "interpret" && data.cards?.length && !data.reading) {
    // 牌已抽出但解读丢了：再请一次 continue/pick 触发解读
    showToast("牌已抽出，正在补解读…", 4200);
    try {
      const again = await post("/api/play/action", {
        action: "pick",
        positions: data.cards.map((c) => c.slot).filter((n) => Number.isFinite(n)),
      });
      if (again.error && !again.reading) {
        showToast(again.error, 7200);
        return false;
      }
      return hydrateFromData(again, { revealIfReady: true });
    } catch (err) {
      showToast(err.message || "补解读失败", 7200);
      return false;
    }
  }

  if (data.stage === "close" || data.stage === "done" || data.done) {
    setWaiting(false);
    setStages(data.stage === "done" ? "close" : data.stage);
    lastStage = data.stage;
    setDock(data.stage, data.done);
    return true;
  }

  setStages(data.stage);
  lastStage = data.stage;
  setDock(data.stage, data.done);
  return true;
}

async function recoverAfterFailure(err, fallbackMessage) {
  const message = err?.message || fallbackMessage || "请求失败";
  const embedded = err?.data && err.data.stage ? err.data : null;
  showToast(`${message}，正在恢复…`, 5200);
  try {
    const data = embedded || (await fetchPlayState());
    if (data.error && data.stage) {
      // 服务端带回了可恢复快照
      showToast(data.error, 7200);
    }
    const ok = await hydrateFromData(data);
    if (!ok) showToast(message, 0);
    return ok;
  } catch (_) {
    showToast(`${message}。可点返回主页后重进，或再试一次。`, 0);
    return false;
  }
}

async function postAudio(blob) {
  const response = await fetch("/api/play/audio", {
    method: "POST",
    headers: { "Content-Type": "audio/wav" },
    body: blob,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "转写失败");
  return data;
}

function applyMeta(data) {
  setHint(data.hints);
  intakeProbes = Number(data.intake_probes || 0);
  const q =
    data.display_question ||
    data.slots?.raw_question ||
    data.slots?.seed ||
    "";
  setQuestionText(q);
  const focus =
    (data.proposed_question || data.slots?.question || "").trim();
  const raw = (q || "").trim();
  if (els.focusHint) {
    if (focus && raw && focus !== raw) {
      els.focusHint.hidden = false;
      els.focusHint.textContent = `按此聚焦解读：${focus}`;
    } else {
      els.focusHint.hidden = true;
      els.focusHint.textContent = "";
    }
  }
}

function fanRowsFor(size) {
  if (size <= 1) return [size];
  if (size <= 4) return [size];
  if (size <= 8) return [Math.ceil(size / 2), Math.floor(size / 2)];
  // 12 张：上行 7、下行 5，略呈扇面
  const top = Math.ceil(size * 0.58);
  return [top, size - top];
}

function applyFanAngles(row) {
  const tokens = [...row.querySelectorAll(".token")];
  const n = tokens.length;
  if (!n) return;
  const span = Math.min(36, 8 + n * 3.2);
  const step = n === 1 ? 0 : span / (n - 1);
  const start = -span / 2;
  tokens.forEach((token, i) => {
    const deg = start + step * i;
    const lift = Math.abs(deg) * 0.55;
    token.style.transform = `rotate(${deg.toFixed(2)}deg) translateY(${lift.toFixed(1)}px)`;
  });
}

function paintTokens(size) {
  resetStickUi();
  els.spread.hidden = false;
  els.spread.replaceChildren();
  els.spread.classList.remove("is-close");
  const rows = fanRowsFor(size);
  let slot = 0;
  rows.forEach((count) => {
    const row = document.createElement("div");
    row.className = "spread-row";
    for (let i = 0; i < count; i += 1) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `token token-${playId}`;
      button.dataset.slot = String(slot);
      button.setAttribute("aria-label", `背面第 ${slot + 1} ${itemNoun}`);
      button.setAttribute("aria-pressed", "false");
      button.innerHTML =
        '<span class="token-inner"><span class="token-back" aria-hidden="true"></span><span class="token-front"><em class="token-pos"></em><strong class="token-name">—</strong><span class="token-meaning"></span></span></span>';
      const captured = slot;
      button.addEventListener("click", () => toggleSlot(captured));
      row.appendChild(button);
      slot += 1;
    }
    els.spread.appendChild(row);
    applyFanAngles(row);
  });
}

function paintStickTube(size) {
  stickSpreadSize = Math.max(1, Number(size) || 8);
  els.spread.replaceChildren();
  els.spread.classList.remove("is-close");
  if (!els.stickRite) return;
  els.stickRite.hidden = false;
  if (els.stickDrawn) els.stickDrawn.hidden = true;
  if (els.btnStickTube) {
    els.btnStickTube.hidden = false;
    els.btnStickTube.disabled = false;
    els.btnStickTube.classList.remove("is-shaking");
  }
  if (els.stickCue) {
    els.stickCue.hidden = false;
    els.stickCue.textContent = "点一下签筒，摇出一支";
  }
}

function showStickResult(card) {
  if (!els.stickRite) return;
  els.stickRite.hidden = false;
  if (els.btnStickTube) {
    els.btnStickTube.classList.remove("is-shaking");
    els.btnStickTube.hidden = true;
  }
  if (els.stickCue) els.stickCue.hidden = true;
  if (els.stickDrawn) els.stickDrawn.hidden = false;
  if (els.stickDrawnName) els.stickDrawnName.textContent = card?.name || "—";
  if (els.stickDrawnMeaning) {
    els.stickDrawnMeaning.textContent = card?.meaning || "";
  }
}

async function shakeAndDrawStick() {
  if (busy || !canPick || playId !== "stick" || lastStage !== "draw") return;
  const size = stickSpreadSize || 8;
  const slot = Math.floor(Math.random() * size);
  canPick = false;
  picked = [slot];
  setDock("draw", false);
  updatePickLabels();
  if (els.btnStickTube) {
    els.btnStickTube.disabled = true;
    els.btnStickTube.classList.add("is-shaking");
  }
  if (els.stickCue) {
    els.stickCue.hidden = false;
    els.stickCue.textContent = "摇签中…";
  }
  trackClient("stick_shake", { slot, size });
  // 与 CSS 两次 0.72s 轻摇对齐，结束后再请求
  await sleep(1500);
  if (els.btnStickTube) els.btnStickTube.classList.remove("is-shaking");
  await submitPick();
}

function refreshPicked() {
  els.spread.querySelectorAll(".token").forEach((node) => {
    const slot = Number(node.dataset.slot);
    const on = picked.includes(slot);
    node.classList.toggle("is-picked", on);
    node.setAttribute("aria-pressed", on ? "true" : "false");
    const order = picked.indexOf(slot);
    node.dataset.order = order >= 0 ? String(order + 1) : "";
  });
  els.spread.querySelectorAll(".spread-row").forEach((row) => applyFanAngles(row));
  updatePickLabels();
  setDock(lastStage, false);
}

function toggleSlot(slot) {
  if (busy || !canPick) return;
  const index = picked.indexOf(slot);
  if (index >= 0) picked.splice(index, 1);
  else if (picked.length < pickCount) picked.push(slot);
  refreshPicked();
}

function showSpread(data) {
  canPick = true;
  awaitingClose = false;
  picked = [];
  pickCount = data.pick_count || pickCount;
  itemNoun = data.item_noun || itemNoun;
  hasSessionProgress = true;
  setLeadVisible(false);
  hideReading();
  hideDonePanel();
  hideTale();
  showTable(true);
  setWaiting(false);
  if (playId === "stick") {
    paintStickTube(data.spread_size || stickSpreadSize || 8);
  } else {
    paintTokens(data.spread_size || 0);
  }
  setStages("draw");
  lastStage = "draw";
  setCompanion(true);
  const invite = (data.assistant_texts || []).filter(Boolean).join(" ");
  if (invite) showToast(invite);
  setDock("draw", false);
  trackClient("spread_shown", {
    size: data.spread_size,
    pick_count: pickCount,
    mode: playId === "stick" ? "tube" : "spread",
  });
}

function applyBootState(data) {
  applySkin(data);
  applyMeta(data);
  applyAsrAvailability(data);
  setStages(data.stage);
  clearSpread();
  hideReading();
  hideDonePanel();
  setWaiting(false);
  showTable(false);
  lastOneStep = "";
  hasSessionProgress = false;
  lastStage = data.stage;
  setDock(data.stage, data.done);
  setCompanion(true);
  if (data.stage === "gather") {
    syncLeadForGather();
    resetTale(data.assistant_texts);
    playCachedIntro(playId);
  } else {
    setLeadVisible(false);
    hideTale();
  }
}

async function revealRitual(data, token) {
  const cards = data.cards || [];
  const reading = data.reading || {};
  const perCard = reading.per_card || [];
  canPick = false;
  awaitingClose = false;
  setLeadVisible(false);
  setDock("draw", false);
  hideReading();
  showTable(true);
  setCompanion(true);

  const focus =
    (data.proposed_question || data.slots?.question || "").trim();
  const raw = (
    data.display_question ||
    data.slots?.raw_question ||
    ""
  ).trim();
  if (els.readingFocus && focus && focus !== raw) {
    els.reading.hidden = false;
    els.readingFocus.hidden = false;
    els.readingFocus.textContent = `按此聚焦解读：${focus}`;
  }

  if (playId === "stick") {
    if (token !== revealToken) return;
    showStickResult(cards[0] || null);
    if (perCard[0]) {
      els.reading.hidden = false;
      els.blockCards.hidden = false;
      const li = document.createElement("li");
      li.textContent = perCard[0];
      li.className = "rise-in";
      els.readingCards.appendChild(li);
    }
    await sleep(FLIP_MS);
  } else {
    for (let i = 0; i < cards.length; i += 1) {
      if (token !== revealToken) return;
      const item = cards[i];
      const tokenEl = els.spread.querySelector(`.token[data-slot="${item.slot}"]`);
      if (tokenEl) {
        const pos = tokenEl.querySelector(".token-pos");
        const name = tokenEl.querySelector(".token-name");
        const meaning = tokenEl.querySelector(".token-meaning");
        if (pos) pos.textContent = item.position ? `第${item.position}` : "";
        if (name) name.textContent = item.name || "—";
        if (meaning) meaning.textContent = item.meaning || "";
        tokenEl.classList.add("face-up", "is-lit");
        tokenEl.setAttribute(
          "aria-label",
          `${item.name || "牌"}：${item.meaning || ""}`
        );
      }
      if (perCard[i]) {
        els.reading.hidden = false;
        els.blockCards.hidden = false;
        const li = document.createElement("li");
        li.textContent = perCard[i];
        li.className = "rise-in";
        els.readingCards.appendChild(li);
        li.scrollIntoView({ block: "nearest", behavior: "smooth" });
      }
      await sleep(FLIP_MS + GAP_MS);
    }
  }

  if (token !== revealToken) return;
  setStages("interpret");
  lastStage = "interpret";
  els.reading.hidden = false;
  if (playId !== "stick") {
    els.spread.querySelectorAll(".token").forEach((node) => {
      if (!node.classList.contains("face-up")) node.classList.add("is-dim");
    });
  }

  const showBlock = async (block, fill) => {
    if (token !== revealToken) return;
    fill();
    block.hidden = false;
    block.classList.remove("rise-in");
    void block.offsetWidth;
    block.classList.add("rise-in");
    block.scrollIntoView({ block: "nearest", behavior: "smooth" });
    await sleep(BLOCK_MS);
  };

  if (reading.overview) {
    await showBlock(els.blockOverview, () => {
      els.readingOverview.textContent = reading.overview;
    });
  }
  if (reading.synthesis) {
    await showBlock(els.blockSynthesis, () => {
      els.readingSynthesis.textContent = reading.synthesis;
    });
  }
  if (reading.one_step) {
    lastOneStep = reading.one_step;
    await showBlock(els.blockStep, () => {
      els.readingStep.textContent = reading.one_step;
    });
  }

  if (token !== revealToken) return;
  if (els.blockOverview && !els.blockOverview.hidden) {
    els.blockOverview.scrollIntoView({ block: "nearest", behavior: "smooth" });
    await sleep(180);
  } else {
    els.reading.scrollIntoView({ block: "nearest", behavior: "smooth" });
    await sleep(180);
  }
  awaitingClose = true;
  setDock("interpret", false);
  showToast("读完后点「听完了」再收束");
}

async function finishReading() {
  if (busy || !awaitingClose) return;
  setBusy(true);
  try {
    const closed = await post("/api/play/action", { action: "continue" });
    awaitingClose = false;
    applyMeta(closed);
    setStages(closed.stage === "done" ? "close" : closed.stage);
    lastStage = closed.stage;
    compactSpreadToRevealed();
    if (els.blockStep && !els.blockStep.hidden) {
      els.blockStep.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    setDock(closed.stage, closed.done);
    setCompanion(true);
    hideTale();
    trackClient("reading_closed", {});
  } catch (err) {
    showToast(err.message || "收束失败");
  } finally {
    setBusy(false);
    setDock(lastStage, false);
  }
}

async function absorb(data) {
  if (data.error) {
    // 带 stage 的错误快照：先恢复界面，再提示
    if (data.stage || data.can_draw || data.cards?.length) {
      showToast(data.error, 7200);
      await hydrateFromData(data);
      return;
    }
    showToast(data.error, 7200);
    return;
  }
  applySkin(data);
  applyMeta(data);
  applyAsrAvailability(data);
  noteLatency(data);
  if (data.display_question || data.intake_probes > 0) hasSessionProgress = true;
  if (data.can_draw) {
    showSpread(data);
    return;
  }
  if (data.cards?.length && data.reading) {
    revealToken += 1;
    const token = revealToken;
    await revealRitual(data, token);
    return;
  }
  setWaiting(false);
  showTable(false);
  setStages(data.stage);
  lastStage = data.stage;
  setCompanion(true);
  if (data.stage === "gather") {
    syncLeadForGather();
    (data.assistant_texts || []).filter(Boolean).forEach((line) => {
      bubbles.push({ role: "assistant", text: line });
    });
    renderTale();
    showTale(true);
    if (speakReply) {
      speakLines(data.assistant_texts);
      speakReply = false;
    }
    els.input.focus();
  } else {
    setLeadVisible(false);
    hideTale();
  }
  setDock(data.stage, data.done);
}

async function runGatherTurn(text) {
  if (busy) return;
  speakReply = false;
  stopAudio();
  setBusy(true);
  bubbles.push({ role: "user", text });
  bubbles.push({ role: "assistant", text: "片刻…", wait: true });
  renderTale();
  showTale(true);
  showTable(false);
  setWaiting(false);
  try {
    const data = await post("/api/play/action", { action: "submit_question", text });
    dropWaitBubble();
    await absorb(data);
  } catch (err) {
    setWaiting(false);
    dropWaitBubble();
    const recovered = await recoverAfterFailure(err, "问询失败");
    if (!recovered) {
      bubbles.push({ role: "assistant", text: err.message || "出错了" });
      renderTale();
      showTale(true);
    } else {
      hideTale();
    }
  } finally {
    speakReply = false;
    setBusy(false);
    setDock(lastStage, false);
  }
}

async function runVoiceDirect(blob) {
  if (busy) return;
  speakReply = true;
  setBusy(true);
  setVoicePhase("transcribe");
  try {
    const data = await postAudio(blob);
    noteLatency(data);
    const text = (data.transcript || "").trim();
    if (!text) throw new Error(data.error || "没有听清");
    setVoicePhase("");
    showToast("");
    trackClient("voice_transcribed", { asr_ms: data.asr_ms || 0 });
    els.input.value = "";
    // 语音直送：转入问询，不再停留编辑；回复需要 TTS
    bubbles.push({ role: "user", text });
    bubbles.push({ role: "assistant", text: "片刻…", wait: true });
    renderTale();
    showTale(true);
    showTable(false);
    setWaiting(false);
    hasSessionProgress = true;
    const turned = await post("/api/play/action", {
      action: "submit_question",
      text,
    });
    dropWaitBubble();
    await absorb(turned);
  } catch (err) {
    speakReply = false;
    setVoicePhase("");
    dropWaitBubble();
    const recovered = await recoverAfterFailure(err, "语音直送失败");
    if (!recovered) {
      showToast(err.message || "语音直送失败，请改打字", 0);
    }
    trackClient("voice_failed", { message: String(err.message || err) });
  } finally {
    setBusy(false);
    setDock(lastStage, false);
  }
}

function restoreStickPick() {
  if (playId !== "stick") return;
  canPick = true;
  picked = [];
  paintStickTube(stickSpreadSize);
  setDock("draw", false);
  updatePickLabels();
}

async function submitPick() {
  if (busy || picked.length !== pickCount) return;
  setBusy(true);
  revealToken += 1;
  const token = revealToken;
  // 立刻收起翻开按钮，避免「展牌中」与可点按钮叠在一起像卡死
  canPick = false;
  setDock("draw", false);
  const waitCopies = [
    ...(waitRotation || []),
    "解读生成中…",
  ];
  setWaiting(true, waitCopies[0] || "展牌中…");
  // 临时用更贴切的轮换文案
  const prevRotation = waitRotation;
  waitRotation = waitCopies;
  try {
    const data = await post("/api/play/action", {
      action: "pick",
      positions: picked.slice(),
    });
    setWaiting(false);
    waitRotation = prevRotation;
    if (data.error && !(data.cards?.length && data.reading)) {
      showToast(data.error, 7200);
      await hydrateFromData(data);
      if (lastStage === "draw" && canPick === false && playId === "stick") {
        restoreStickPick();
      } else if (lastStage === "draw" && playId !== "stick") {
        canPick = true;
        refreshPicked();
      }
      return;
    }
    applySkin(data);
    applyMeta(data);
    if (data.cards?.length && data.reading) {
      await revealRitual(data, token);
    } else {
      showToast(data.error || "还没拿到牌面，请再试一次", 7200);
      const recovered = await hydrateFromData(data);
      if (!recovered) {
        if (playId === "stick") restoreStickPick();
        else {
          canPick = true;
          refreshPicked();
        }
      }
    }
  } catch (err) {
    setWaiting(false);
    waitRotation = prevRotation;
    const recovered = await recoverAfterFailure(err, "翻开失败");
    if (!recovered) {
      if (playId === "stick") restoreStickPick();
      else {
        canPick = true;
        refreshPicked();
      }
    }
  } finally {
    waitRotation = prevRotation;
    setBusy(false);
    setDock(lastStage, false);
  }
}

function startUrl(play) {
  const params = new URLSearchParams();
  params.set("play", play || "tarot");
  if (DEMO_SEED != null) params.set("seed", String(DEMO_SEED));
  return `/api/play/start?${params.toString()}`;
}

function setEntryButtonsBusy(on) {
  els.entryPlays.forEach((btn) => {
    btn.disabled = on;
  });
}

function showEntryGate() {
  stopAudio();
  speakReply = false;
  hasSessionProgress = false;
  intakeProbes = 0;
  bubbles = [];
  picked = [];
  canPick = false;
  awaitingClose = false;
  lastStage = "gather";
  setWaiting(false);
  showToast("");
  document.body.classList.add("is-gated");
  if (els.entryGate) els.entryGate.hidden = false;
  if (els.riteMain) els.riteMain.hidden = true;
  setEntryButtonsBusy(false);
}

function showRiteMain() {
  document.body.classList.remove("is-gated");
  if (els.entryGate) els.entryGate.hidden = true;
  if (els.riteMain) els.riteMain.hidden = false;
}

async function enterPlay(play) {
  const next = play || "tarot";
  if (busy) return;
  setBusy(true);
  setEntryButtonsBusy(true);
  speakReply = false;
  stopAudio();
  try {
    const data = await post(startUrl(next), {});
    showRiteMain();
    applyBootState(data);
    trackClient("entry_enter", { play: next });
  } catch (err) {
    showEntryGate();
    showToast(err.message || "入场失败", 5200);
  } finally {
    setBusy(false);
    setEntryButtonsBusy(false);
  }
}

async function boot() {
  const params = new URLSearchParams(window.location.search);
  // 默认停在入口选玩法；仅 seed / enter=1 直达（便于演示与自动化）
  const auto = params.get("enter") === "1" || DEMO_SEED != null;
  if (auto) {
    await enterPlay(params.get("play") || "tarot");
    return;
  }
  showEntryGate();
}

function submitGather() {
  const text = els.input.value.trim();
  if (!text || voicePhase === "listen" || voicePhase === "transcribe") return;
  els.input.value = "";
  setVoicePhase("");
  showToast("");
  hasSessionProgress = true;
  if (els.questionWrap.hidden) setQuestionText(text);
  runGatherTurn(text);
}

async function submitAsk() {
  const text = els.askInput.value.trim();
  if (!text || busy) return;
  speakReply = false;
  stopAudio();
  els.askInput.value = "";
  setBusy(true);
  bubbles = [{ role: "user", text }];
  renderTale();
  showTale(true);
  try {
    const data = await post("/api/play/action", { action: "ask_again", text });
    await absorb(data);
  } catch (err) {
    showToast(err.message || "出错了");
  } finally {
    speakReply = false;
    setBusy(false);
    setDock(lastStage, false);
  }
}

function sessionNeedsConfirm() {
  return (
    hasSessionProgress ||
    lastStage !== "gather" ||
    intakeProbes > 0 ||
    Boolean(els.questionWrap && !els.questionWrap.hidden)
  );
}

async function goHome() {
  if (busy || homeLock || confirmOpen) return;
  clearVoiceForSwitch();
  homeLock = true;
  syncHomeBtn();
  try {
    if (sessionNeedsConfirm()) {
      const ok = await askConfirm("返回主页会丢掉当前这一局，确定吗？");
      if (!ok) {
        trackClient("home_cancel", { from: playId });
        return;
      }
    }
    // 立刻回入口；不要 await end（会走 LLM「结束」，体感卡死）
    // 下次 enterPlay 的 /api/play/start 会重建引擎
    const from = playId;
    revealToken += 1;
    setBusy(false);
    showEntryGate();
    trackClient("back_to_entry", { from, via: "home" });
  } finally {
    homeLock = false;
    syncHomeBtn();
  }
}

els.gatherForm.addEventListener("submit", (event) => {
  event.preventDefault();
  submitGather();
});

els.askForm.addEventListener("submit", (event) => {
  event.preventDefault();
  submitAsk();
});

els.input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    submitGather();
  }
});

els.askInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    submitAsk();
  }
});

async function toggleMic() {
  if (busy || lastStage !== "gather") return;
  if (!asrAvailable && voicePhase !== "listen") {
    showToast("语音入口未就绪，请打字送出", 0);
    return;
  }
  if (voicePhase === "listen" && capture) {
    const current = capture;
    capture = null;
    setVoicePhase("transcribe");
    const result = await current.finish();
    if (!result || result.tooShort) {
      setVoicePhase("");
      showToast("说短了，再录长一点，或直接打字");
      return;
    }
    if (!result.blob) {
      setVoicePhase("");
      showToast(result.error || "录音失败");
      return;
    }
    await runVoiceDirect(result.blob);
    return;
  }
  if (voicePhase && voicePhase !== "edit") return;
  try {
    capture = await startCapture();
  } catch (_) {
    showToast("麦克风没开。请在浏览器设置里允许本站使用麦克风，或改用打字。");
    trackClient("mic_denied", {});
    return;
  }
  setVoicePhase("listen");
  trackClient("mic_start", {});
}

els.btnMic.addEventListener("click", (event) => {
  event.preventDefault();
  toggleMic();
});

els.btnCancelVoice.addEventListener("click", () => {
  if (!capture) return;
  capture.cancel();
  capture = null;
  setVoicePhase("");
  showToast("已取消这一段");
  trackClient("mic_cancel", {});
});

els.btnReveal.addEventListener("click", () => {
  submitPick();
});

if (els.btnStickTube) {
  els.btnStickTube.addEventListener("click", () => {
    shakeAndDrawStick();
  });
}

els.btnCloseReading.addEventListener("click", () => {
  finishReading();
});

els.btnEnd.addEventListener("click", async () => {
  if (busy) return;
  setBusy(true);
  try {
    const data = await post("/api/play/action", { action: "end" });
    applyMeta(data);
    applyAsrAvailability(data);
    setStages(data.stage);
    hideTale();
    clearSpread();
    hideReading();
    showTable(false);
    setLeadVisible(false);
    setCompanion(false);
    showDonePanel();
    lastStage = data.stage;
    setDock(data.stage, data.done);
    showToast("");
  } finally {
    setBusy(false);
    setDock(lastStage, true);
  }
});

if (els.confirmOk) {
  els.confirmOk.addEventListener("click", () => settleConfirm(true));
}
if (els.confirmCancel) {
  els.confirmCancel.addEventListener("click", () => settleConfirm(false));
}
if (els.confirmVeil) {
  els.confirmVeil.addEventListener("click", (event) => {
    if (event.target === els.confirmVeil) settleConfirm(false);
  });
}

els.btnRestart.addEventListener("click", () => {
  if (busy || homeLock) return;
  const from = playId;
  revealToken += 1;
  clearVoiceForSwitch();
  setBusy(false);
  showEntryGate();
  trackClient("back_to_entry", { from, via: "restart" });
});

if (els.btnHome) {
  els.btnHome.addEventListener("click", () => {
    goHome();
  });
}

els.entryPlays.forEach((btn) => {
  btn.addEventListener("click", () => {
    enterPlay(btn.dataset.play);
  });
});

boot();
