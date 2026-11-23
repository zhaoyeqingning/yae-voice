const STAGE_ORDER = ["gather", "confirm", "draw", "interpret", "close", "done"];

const HINT_COPY = {
  gather_without_question: "抽牌前需要先有一个问题。",
  interpret_before_draw: "抽牌前我先不解读。",
  draw_without_question: "还没有确认问题。",
  reading_missing_context: "牌面或问题还不全，暂时不能解读。",
  coach_missing_raw: "还没有原话，无法改写。",
};

const els = {
  stages: [...document.querySelectorAll(".stage-lamp")],
  questionLabel: document.getElementById("question-label"),
  questionPill: document.getElementById("question-pill"),
  proposeReason: document.getElementById("propose-reason"),
  narration: document.getElementById("narration"),
  hint: document.getElementById("hint"),
  reading: document.getElementById("reading"),
  readingOverview: document.getElementById("reading-overview"),
  readingCards: document.getElementById("reading-cards"),
  readingSynthesis: document.getElementById("reading-synthesis"),
  readingStep: document.getElementById("reading-step"),
  gatherForm: document.getElementById("gather-form"),
  askForm: document.getElementById("ask-form"),
  actions: document.getElementById("actions"),
  input: document.getElementById("input"),
  askInput: document.getElementById("ask-input"),
  btnAccept: document.getElementById("btn-accept"),
  btnOriginal: document.getElementById("btn-original"),
  btnDraw: document.getElementById("btn-draw"),
  btnContinue: document.getElementById("btn-continue"),
  btnEnd: document.getElementById("btn-end"),
  btnRestart: document.getElementById("btn-restart"),
  cards: [1, 2, 3].map((n) => document.getElementById(`card-${n}`)),
};

let busy = false;
let lastReading = null;

function setBusy(on) {
  busy = on;
  document.body.classList.toggle("is-busy", on);
}

function setStages(current) {
  const idx = STAGE_ORDER.indexOf(current === "done" ? "close" : current);
  els.stages.forEach((lamp) => {
    const key = lamp.dataset.stage;
    const lampIdx = STAGE_ORDER.indexOf(key);
    lamp.classList.toggle(
      "is-active",
      key === current || (current === "done" && key === "close")
    );
    lamp.classList.toggle("is-done", lampIdx >= 0 && lampIdx < idx);
  });
}

function setQuestion(data) {
  const stage = data.stage;
  if (stage === "confirm") {
    els.questionLabel.textContent = "改写提案";
    els.questionPill.textContent = data.proposed_question || data.slots?.raw_question || "—";
    if (data.propose_reason) {
      els.proposeReason.hidden = false;
      els.proposeReason.textContent = data.propose_reason;
    } else {
      els.proposeReason.hidden = true;
    }
    return;
  }
  els.proposeReason.hidden = true;
  els.questionLabel.textContent = "你问的是";
  const q = data.slots?.question || data.slots?.raw_question;
  els.questionPill.textContent = q?.trim() ? q.trim() : "尚未写下问题";
}

function setNarration(lines) {
  els.narration.textContent = (lines || []).filter(Boolean).join("\n") || "…";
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

function setReading(stageName, reading) {
  const show = ["interpret", "close", "done"].includes(stageName);
  if (!show) {
    lastReading = null;
    els.reading.hidden = true;
    return;
  }
  if (reading) lastReading = reading;
  if (!lastReading) {
    els.reading.hidden = true;
    return;
  }
  els.reading.hidden = false;
  els.readingOverview.textContent = lastReading.overview || "";
  els.readingSynthesis.textContent = lastReading.synthesis || "";
  els.readingStep.textContent = lastReading.one_step || "";
  els.readingCards.replaceChildren();
  (lastReading.per_card || []).forEach((line) => {
    const li = document.createElement("li");
    li.textContent = line;
    els.readingCards.appendChild(li);
  });
}

function setDock(stageName, done) {
  const gather = stageName === "gather";
  const confirm = stageName === "confirm";
  const draw = stageName === "draw";
  const interpret = stageName === "interpret";
  const close = stageName === "close";
  const finished = stageName === "done" || done;

  els.gatherForm.hidden = !gather;
  els.askForm.hidden = !(confirm || (close && !finished));
  els.askInput.placeholder = confirm ? "自己改一句…" : "换一个问题…";
  els.actions.hidden = !(confirm || draw || interpret || close || finished);

  els.btnAccept.hidden = !confirm;
  els.btnOriginal.hidden = !confirm;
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
  if (data.stage === "gather") {
    lastReading = null;
    if (!data.cards?.length) resetCards();
  }
  setStages(data.stage);
  setQuestion(data);
  setNarration(data.assistant_texts);
  setHint(data.hints);
  renderCards(data.cards);
  setReading(data.stage, data.reading);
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
    applyState(await post("/api/play/start", {}));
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
  runAction("submit_question", text);
});

els.askForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = els.askInput.value.trim();
  if (!text) return;
  els.askInput.value = "";
  if (stageIsConfirm()) runAction("text", text);
  else runAction("ask_again", text);
});

function stageIsConfirm() {
  return document.querySelector('.stage-lamp[data-stage="confirm"].is-active');
}

els.btnAccept.addEventListener("click", () => runAction("accept_proposed"));
els.btnOriginal.addEventListener("click", () => runAction("use_original"));
els.btnDraw.addEventListener("click", () => runAction("draw"));
els.btnContinue.addEventListener("click", () => runAction("continue"));
els.btnEnd.addEventListener("click", () => runAction("end"));
els.btnRestart.addEventListener("click", () => runAction("restart"));

boot();
