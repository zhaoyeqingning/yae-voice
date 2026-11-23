const STAGE_ORDER = ["gather", "draw", "interpret", "close", "done"];

const HINT_COPY = {
  gather_without_question: "抽牌前需要先有一个问题。",
  interpret_before_draw: "抽牌前我先不解读。",
  draw_without_question: "还没有问题，先回到采集。",
  reading_missing_context: "牌面或问题还不全，暂时不能解读。",
};

const els = {
  stages: [...document.querySelectorAll(".stage-lamp")],
  questionPill: document.getElementById("question-pill"),
  narration: document.getElementById("narration"),
  hint: document.getElementById("hint"),
  reading: document.getElementById("reading"),
  readingText: document.getElementById("reading-text"),
  gatherForm: document.getElementById("gather-form"),
  askForm: document.getElementById("ask-form"),
  actions: document.getElementById("actions"),
  input: document.getElementById("input"),
  askInput: document.getElementById("ask-input"),
  btnDraw: document.getElementById("btn-draw"),
  btnContinue: document.getElementById("btn-continue"),
  btnEnd: document.getElementById("btn-end"),
  btnRestart: document.getElementById("btn-restart"),
  cards: [1, 2, 3].map((n) => document.getElementById(`card-${n}`)),
};

let busy = false;
let stage = "gather";
let lastReading = "";

function setBusy(on) {
  busy = on;
  document.body.classList.toggle("is-busy", on);
}

function setStages(current) {
  stage = current;
  const idx = STAGE_ORDER.indexOf(current === "done" ? "close" : current);
  els.stages.forEach((lamp) => {
    const key = lamp.dataset.stage;
    const lampIdx = STAGE_ORDER.indexOf(key);
    lamp.classList.toggle("is-active", key === current || (current === "done" && key === "close"));
    lamp.classList.toggle("is-done", lampIdx < idx);
  });
}

function setQuestion(text) {
  els.questionPill.textContent = text?.trim() ? text.trim() : "尚未写下问题";
}

function setNarration(lines) {
  const text = (lines || []).filter(Boolean).join("\n");
  els.narration.textContent = text || "…";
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

function resetCards() {
  els.cards.forEach((card) => {
    card.classList.remove("face-up");
    card.querySelector(".card-name").textContent = "—";
    card.querySelector(".card-meaning").textContent = "";
  });
}

function renderCards(cards) {
  if (!cards?.length) {
    resetCards();
    return;
  }
  cards.forEach((item, i) => {
    const card = els.cards[i];
    if (!card) return;
    card.querySelector(".card-name").textContent = item.name || "—";
    card.querySelector(".card-meaning").textContent = item.meaning || "";
    requestAnimationFrame(() => card.classList.add("face-up"));
  });
}

function setReading(stageName, texts, cards) {
  const show = stageName === "interpret" || stageName === "close" || stageName === "done";
  if (!show) {
    lastReading = "";
    els.reading.hidden = true;
    els.readingText.textContent = "";
    return;
  }
  // 解读正文：去掉抽牌提示；收束阶段沿用上一句解读
  const body = (texts || [])
    .filter((t) => t && !t.includes("三张牌出来了") && !t.includes("这一签先收到"))
    .join("\n")
    .trim();
  if (body && cards?.length) lastReading = body;
  if (!lastReading) {
    els.reading.hidden = true;
    return;
  }
  els.reading.hidden = false;
  els.readingText.textContent = lastReading;
}

function setDock(stageName, done) {
  const gather = stageName === "gather";
  const draw = stageName === "draw";
  const interpret = stageName === "interpret";
  const close = stageName === "close";
  const finished = stageName === "done" || done;

  els.gatherForm.hidden = !gather;
  els.askForm.hidden = !(close && !finished);
  els.actions.hidden = !(draw || interpret || close || finished);

  els.btnDraw.hidden = !draw;
  els.btnContinue.hidden = !interpret;
  els.btnEnd.hidden = !(close && !finished);
  els.btnRestart.hidden = !finished;
}

function applyState(data) {
  if (data.error) {
    setNarration([data.error]);
    return;
  }
  if (data.stage === "gather" || data.stage === "draw") {
    if (!(data.cards && data.cards.length)) lastReading = "";
  }
  if (data.stage === "gather" && !data.cards?.length) resetCards();
  setStages(data.stage);
  setQuestion(data.slots?.question);
  setNarration(data.assistant_texts);
  setHint(data.hints);
  renderCards(data.cards);
  setReading(data.stage, data.assistant_texts, data.cards);
  setDock(data.stage, data.done);
}

async function post(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  return response.json();
}

async function runAction(action, text = "") {
  if (busy) return;
  setBusy(true);
  try {
    const data = await post("/api/play/action", { action, text });
    applyState(data);
  } catch (err) {
    setNarration([`出错了：${err.message || err}`]);
  } finally {
    setBusy(false);
  }
}

async function boot() {
  setBusy(true);
  try {
    const data = await post("/api/play/start", {});
    applyState(data);
  } catch (err) {
    setNarration([`入场失败：${err.message || err}`]);
  } finally {
    setBusy(false);
  }
}

els.gatherForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = els.input.value.trim();
  if (!text) return;
  els.input.value = "";
  runAction("confirm_question", text);
});

els.askForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = els.askInput.value.trim();
  if (!text) return;
  els.askInput.value = "";
  runAction("ask_again", text);
});

els.btnDraw.addEventListener("click", () => runAction("draw"));
els.btnContinue.addEventListener("click", () => runAction("continue"));
els.btnEnd.addEventListener("click", () => runAction("end"));
els.btnRestart.addEventListener("click", () => runAction("restart"));

boot();
