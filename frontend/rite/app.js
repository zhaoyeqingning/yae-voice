const STAGE_ORDER = ["gather", "draw", "interpret", "close", "done"];

const HINT_COPY = {
  gather_without_question: "抽牌前需要先有一个问题。",
  interpret_before_draw: "牌阵还未打开。",
  draw_without_question: "还没有问题。",
  reading_missing_context: "牌面或问题还不全。",
  coach_missing_raw: "还没有原话，无法成问。",
};

const FLIP_MS = 520;
const GAP_MS = 280;
const BLOCK_MS = 360;

const els = {
  stages: [...document.querySelectorAll(".stage-lamp")],
  readerBadge: document.getElementById("reader-badge"),
  questionLabel: document.getElementById("question-label"),
  questionPill: document.getElementById("question-pill"),
  narration: document.getElementById("narration"),
  hint: document.getElementById("hint"),
  table: document.getElementById("table"),
  waitVeil: document.getElementById("wait-veil"),
  waitCopy: document.getElementById("wait-copy"),
  reading: document.getElementById("reading"),
  blockOverview: document.getElementById("block-overview"),
  blockCards: document.getElementById("block-cards"),
  blockSynthesis: document.getElementById("block-synthesis"),
  blockStep: document.getElementById("block-step"),
  readingOverview: document.getElementById("reading-overview"),
  readingCards: document.getElementById("reading-cards"),
  readingSynthesis: document.getElementById("reading-synthesis"),
  readingStep: document.getElementById("reading-step"),
  gatherForm: document.getElementById("gather-form"),
  askForm: document.getElementById("ask-form"),
  actions: document.getElementById("actions"),
  input: document.getElementById("input"),
  askInput: document.getElementById("ask-input"),
  btnEnd: document.getElementById("btn-end"),
  btnRestart: document.getElementById("btn-restart"),
  cards: [1, 2, 3].map((n) => document.getElementById(`card-${n}`)),
};

let busy = false;
let revealToken = 0;
let lastStage = "gather";

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function setBusy(on) {
  busy = on;
  document.body.classList.toggle("is-busy", on);
}

function setWaiting(on, copy = "成局中…") {
  els.table.classList.toggle("is-waiting", on);
  els.waitVeil.hidden = !on;
  if (on) els.waitCopy.textContent = copy;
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
  els.questionLabel.textContent = "你问的是";
  const q = (text || "").trim();
  els.questionPill.textContent = q || "尚未写下问题";
}

function setNarration(lines) {
  const text = (lines || []).filter(Boolean).join("\n").trim();
  els.narration.textContent = text || "";
  els.narration.hidden = !text;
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
    card.classList.remove("face-up", "is-lit");
    const name = card.querySelector(".card-name");
    if (name) name.textContent = "—";
  });
}

function hideReading() {
  els.reading.hidden = true;
  els.blockOverview.hidden = true;
  els.blockCards.hidden = true;
  els.blockSynthesis.hidden = true;
  els.blockStep.hidden = true;
  els.readingCards.replaceChildren();
}

function setDock(stageName, done) {
  const gather = stageName === "gather";
  const close = stageName === "close";
  const finished = stageName === "done" || done;
  const ritualBusy = ["draw", "interpret"].includes(stageName) && busy;

  els.gatherForm.hidden = !gather || ritualBusy;
  els.askForm.hidden = !(close && !finished);
  els.actions.hidden = !(close || finished);
  els.btnEnd.hidden = !(close && !finished);
  els.btnRestart.hidden = !finished;
}

function setReaderBadge(reader) {
  if (!reader) {
    els.readerBadge.hidden = true;
    return;
  }
  els.readerBadge.hidden = false;
  els.readerBadge.textContent = reader.startsWith("llm:")
    ? reader.slice(4)
    : reader === "template"
      ? "模板"
      : reader;
}

async function revealRitual(data, token) {
  const cards = data.cards || [];
  const reading = data.reading || {};
  const perCard = reading.per_card || [];

  hideReading();
  resetCards();
  setStages("draw");
  setNarration([]);

  for (let i = 0; i < cards.length; i += 1) {
    if (token !== revealToken) return;
    const card = els.cards[i];
    const item = cards[i];
    if (!card || !item) continue;
    card.querySelector(".card-name").textContent = item.name || "—";
    // eslint-disable-next-line no-await-in-loop
    await sleep(40);
    card.classList.add("face-up", "is-lit");
    if (perCard[i]) {
      els.reading.hidden = false;
      els.blockCards.hidden = false;
      const li = document.createElement("li");
      li.textContent = perCard[i];
      li.className = "rise-in";
      els.readingCards.appendChild(li);
    }
    // eslint-disable-next-line no-await-in-loop
    await sleep(FLIP_MS + GAP_MS);
  }

  if (token !== revealToken) return;
  setStages("interpret");
  els.reading.hidden = false;

  const showBlock = async (block, fill) => {
    if (token !== revealToken) return;
    fill();
    block.hidden = false;
    block.classList.remove("rise-in");
    void block.offsetWidth;
    block.classList.add("rise-in");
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
    await showBlock(els.blockStep, () => {
      els.readingStep.textContent = reading.one_step;
    });
  }

  if (token !== revealToken) return;
  // 收束：静默推进，露出结束 / 再问
  const closed = await post("/api/play/action", { action: "continue" });
  if (token !== revealToken) return;
  applyMeta(closed);
  setStages(closed.stage === "done" ? "close" : closed.stage);
  setDock(closed.stage, closed.done);
  setNarration(closed.assistant_texts);
  lastStage = closed.stage;
}

function applyMeta(data) {
  setReaderBadge(data.reader);
  setHint(data.hints);
  const q =
    data.display_question ||
    data.slots?.raw_question ||
    data.slots?.question ||
    "";
  if (q) setQuestionText(q);
}

function applyBootState(data) {
  applyMeta(data);
  setStages(data.stage);
  setNarration(data.assistant_texts);
  resetCards();
  hideReading();
  setWaiting(false);
  setDock(data.stage, data.done);
  lastStage = data.stage;
}

async function post(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  return response.json();
}

async function runRitual(action, text) {
  if (busy) return;
  setBusy(true);
  revealToken += 1;
  const token = revealToken;

  if (text) setQuestionText(text);
  setStages("draw");
  setDock("draw", false);
  hideReading();
  resetCards();
  setNarration([]);
  setWaiting(true, action === "ask_again" ? "重新成局…" : "成局中…");

  try {
    const data = await post("/api/play/action", { action, text });
    if (data.error) {
      setWaiting(false);
      setNarration([data.error]);
      els.hint.hidden = false;
      els.hint.textContent = data.error;
      setDock(lastStage, false);
      return;
    }
    applyMeta(data);
    setWaiting(false);

    if (data.cards?.length && data.reading) {
      await revealRitual(data, token);
    } else {
      setStages(data.stage);
      setNarration(data.assistant_texts);
      setDock(data.stage, data.done);
      lastStage = data.stage;
    }
  } catch (err) {
    setWaiting(false);
    setNarration([`出错了：${err.message || err}`]);
    setDock("gather", false);
  } finally {
    setBusy(false);
  }
}

async function boot() {
  setBusy(true);
  try {
    applyBootState(await post("/api/play/start", {}));
  } catch (err) {
    setNarration([`入场失败：${err.message || err}`]);
  } finally {
    setBusy(false);
  }
}

function submitGather() {
  const text = els.input.value.trim();
  if (!text) return;
  els.input.value = "";
  runRitual("submit_question", text);
}

function submitAsk() {
  const text = els.askInput.value.trim();
  if (!text) return;
  els.askInput.value = "";
  runRitual("ask_again", text);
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

els.btnEnd.addEventListener("click", async () => {
  if (busy) return;
  setBusy(true);
  try {
    const data = await post("/api/play/action", { action: "end" });
    applyMeta(data);
    setStages(data.stage);
    setNarration(data.assistant_texts);
    setDock(data.stage, data.done);
    lastStage = data.stage;
  } finally {
    setBusy(false);
  }
});

els.btnRestart.addEventListener("click", async () => {
  if (busy) return;
  setBusy(true);
  revealToken += 1;
  try {
    applyBootState(await post("/api/play/action", { action: "restart" }));
  } finally {
    setBusy(false);
  }
});

boot();
