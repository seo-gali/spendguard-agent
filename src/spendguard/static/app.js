import { fitHeight, resetTemplate } from "./scenarios.js";
import { appendTurn } from "./answer.js";
import { readRecords, saveRecord, deleteRecord, renderHistory, historyDate, recordTurns, suggestions } from "./history.js";
import { requestDecision } from "./api.js";

const byId = id => document.getElementById(id);
const question = byId("question");
const follow = byId("follow-up-question");
const processing = byId("processing-blocker");
const confirmDelete = byId("confirm-delete");
const historyPanel = byId("history-panel");
const result = byId("decision-result");
const cards = byId("decision-cards");
const themeButton = byId("theme");
const root = document.documentElement;
let active = newConversation();
let controller = null;
let deletion = null;

function newConversation() {
  return { turns: [], id: null, recordId: null, save: true, choices: [], metrics: null };
}

function setTheme(dark) {
  root.dataset.theme = dark ? "dark" : "light";
  themeButton.setAttribute("aria-pressed", String(dark));
}
setTheme(root.dataset.theme === "dark");
themeButton.addEventListener("click", () => {
  setTheme(root.dataset.theme !== "dark");
  theme = root.dataset.theme;
  try { localStorage.setItem("spendguard:theme", theme); } catch {}
});
systemDark.addEventListener("change", event => {
  if (!theme) setTheme(event.matches);
});

function error(message = "") {
  const notice = byId("error");
  notice.textContent = message;
  notice.hidden = !message;
  if (message) notice.scrollIntoView({ block: "nearest" });
}

function show(panel) {
  for (const section of [historyPanel, byId("question-panel"), result]) {
    section.hidden = panel !== section;
  }
  byId("open-history").setAttribute("aria-expanded", String(panel === historyPanel));
}

function setFollow(value) {
  follow.value = value;
  fitHeight(follow);
  follow.focus();
}

function continueFrom(record, value = "") {
  active = newConversation();
  active.turns = recordTurns(record);
  active.recordId = record.id;
  active.choices = suggestions(record.suggestedFollowups);
  history.replaceState(null, "", "#question");
  renderResult();
  setFollow(value);
}

function renderResult(record = null) {
  const turns = record ? recordTurns(record) : active.turns;
  const choices = record ? suggestions(record.suggestedFollowups) : active.choices;
  show(result);
  byId("original-question-text").textContent = turns[0].question;
  cards.replaceChildren();
  turns.forEach((turn, index) => appendTurn(cards, turn, index === 0));
  const metrics = byId("workflow-metrics");
  metrics.hidden = !!record || !active.metrics;
  if (!metrics.hidden) metrics.textContent = active.metrics;
  byId("history-detail").hidden = !record;
  byId("follow-up-form").hidden = !!record;
  if (record) {
    const created = historyDate(record.createdAt);
    const updated = historyDate(record.updatedAt);
    byId("history-detail-date").textContent = created === updated
      ? created : "처음 저장 " + created + " · 수정 " + updated;
    byId("return-active-decision").hidden = !active.turns.length;
    byId("continue-history").onclick = () => continueFrom(record);
  }
  byId("follow-up-suggestions").replaceChildren(...choices.map(text => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.textContent = text;
    chip.addEventListener("click", () => record ? continueFrom(record, text) : setFollow(text));
    return chip;
  }));
  fitHeight(follow);
}

function route() {
  if (controller) return;
  error();
  const hash = location.hash;
  if (hash === "#history" || hash.startsWith("#history/")) {
    let records;
    try {
      records = readRecords();
    } catch {
      show(historyPanel);
      renderHistory([]);
      byId("history-empty").hidden = true;
      error("기록을 읽을 수 없습니다. 브라우저 저장소를 확인해 주세요.");
      return;
    }
    const record = records.find(item => "#history/" + encodeURIComponent(item.id) === hash);
    if (record) {
      renderResult(record);
      byId("original-question-text").focus();
    } else {
      if (hash !== "#history") history.replaceState(null, "", "#history");
      show(historyPanel);
      renderHistory(records);
      byId("history-heading").focus();
    }
    window.scrollTo(0, 0);
  } else if (active.turns.length) {
    renderResult();
    byId("original-question-text").focus();
  } else {
    show(byId("question-panel"));
    fitHeight(question);
  }
}

function askDeletion(record = null) {
  deletion = record?.id || null;
  byId("confirm-title").textContent = record ? "이 기록을 삭제할까요?" : "최근 기록을 모두 삭제할까요?";
  byId("delete-target").textContent = record?.title || record?.firstQuestion || "삭제한 기록은 복구할 수 없습니다.";
  confirmDelete.returnValue = "";
  confirmDelete.showModal();
}

confirmDelete.addEventListener("close", () => {
  if (confirmDelete.returnValue !== "confirm") return;
  try {
    deleteRecord(deletion);
    if (!deletion || active.recordId === deletion) {
      active.recordId = null;
      active.save = !active.turns.length;
    }
    route();
  } catch {
    error("기록을 삭제하지 못했습니다. 브라우저 저장소를 확인해 주세요.");
  }
});
byId("history-list").addEventListener("click", event => {
  const button = event.target.closest("[data-delete-history-id]");
  if (!button) return;
  try {
    const record = readRecords().find(item => item.id === button.dataset.deleteHistoryId);
    if (record) askDeletion(record);
    else route();
  } catch {
    error("기록을 읽지 못했습니다. 브라우저 저장소를 확인해 주세요.");
  }
});
byId("clear-history").addEventListener("click", () => askDeletion());
byId("return-active-decision").addEventListener("click", () => { location.hash = "question"; });
window.addEventListener("hashchange", route);
window.addEventListener("storage", event => {
  if (event.key === "spendguard:decision-history:v1" && location.hash.startsWith("#history")) route();
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !document.querySelector("dialog[open]") && location.hash.startsWith("#history")) {
    location.hash = historyPanel.hidden ? "history" : "question";
  }
});

function commitAnswer(asked, decision) {
  const metrics = decision.metadata || {};
  const count = metrics.mcp_calls?.filter(call => call.tool !== "update_decision_state" && call.status !== "failed").length || 0;
  active.metrics = [
    metrics.search_calls && "검색 " + metrics.search_calls + "회",
    count && "계산 " + count + "회",
    metrics.latency_ms && (metrics.latency_ms < 1000 ? "1초 미만" : Math.round(metrics.latency_ms / 1000) + "초"),
  ].filter(Boolean).join(" · ");
  active.id = metrics.conversation_id || null;
  active.turns.push({ question: asked, answer: decision.answer, sources: decision.sources });
  active.choices = suggestions(decision.suggested_followups);
  follow.value = "";
  renderResult();
  const target = active.turns.length > 1 ? cards.lastElementChild.previousElementSibling : byId("original-question-text");
  target.tabIndex = -1;
  target.focus({ preventScroll: true });
  if (active.turns.length === 1) window.scrollTo(0, 0);
  else target.scrollIntoView({ block: "start" });
  if (active.save) {
    try {
      active.recordId = saveRecord(active.recordId, active.turns, active.choices);
      active.save = !!active.recordId;
    } catch {
      error("답변을 기록에 저장하지 못했습니다. 브라우저 저장 공간을 확인해 주세요.");
    }
  }
}

async function submit(input) {
  if (controller) return;
  const asked = input.value.trim();
  if (!asked) {
    input.focus();
    error("질문을 입력해 주세요.");
    return;
  }
  error();
  controller = new AbortController();
  const started = performance.now();
  const setStage = text => { byId("processing-message").textContent = text; };
  const elapsed = () => { byId("processing-detail").textContent = "경과 시간 " + Math.floor((performance.now() - started) / 1000) + "초"; };
  setStage("질문 확인 중");
  elapsed();
  processing.showModal();
  input.form.setAttribute("aria-busy", "true");
  const timer = setInterval(elapsed, 1000);
  const timeout = setTimeout(() => controller.abort("timeout"), 250000);
  const { signal } = controller;
  let decision;
  let failure;
  try {
    decision = await requestDecision(asked, active.turns, active.id, signal, setStage);
  } catch (reason) {
    failure = signal.aborted
      ? signal.reason === "timeout" ? "분석 시간이 초과됐습니다. 다시 시도해 주세요." : "분석을 중단했습니다."
      : reason.message;
  } finally {
    clearInterval(timer);
    clearTimeout(timeout);
    controller.abort();
    controller = null;
    input.form.removeAttribute("aria-busy");
    processing.close();
  }
  if (decision) commitAnswer(asked, decision);
  else {
    input.focus();
    error(failure);
  }
  if (location.hash.startsWith("#history")) route();
}

byId("cancel-request").addEventListener("click", () => controller?.abort());
processing.addEventListener("cancel", event => {
  event.preventDefault();
  controller?.abort();
});
for (const input of [question, follow]) {
  input.form.addEventListener("submit", event => {
    event.preventDefault();
    submit(input);
  });
  input.addEventListener("input", () => fitHeight(input));
  input.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
      event.preventDefault();
      input.form.requestSubmit();
    }
  });
}
window.addEventListener("resize", () => fitHeight(result.hidden ? question : follow));
document.querySelector("[data-new-decision]").addEventListener("click", event => {
  event.preventDefault();
  active = newConversation();
  question.value = follow.value = "";
  resetTemplate();
  cards.replaceChildren();
  history.replaceState(null, "", "#question");
  route();
  question.focus();
});
route();
