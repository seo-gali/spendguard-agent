import { fitHeight, hasQuestionDraft, missingTemplateInput, resetTemplate } from "./scenarios.js";
import { appendTurn } from "./answer.js";
import { HistoryFormatError, readRecords, saveRecord, deleteRecord, renderHistory, historyDate, recordTurns, suggestions } from "./history.js";
import { requestDecision } from "./api.js";

const byId = id => document.getElementById(id);
const question = byId("question");
const follow = byId("follow-up-question");
const processing = byId("processing-blocker");
const confirmDelete = byId("confirm-delete");
const confirmChange = byId("confirm-change");
const heading = byId("original-question-text");
const toggleQuestion = byId("toggle-question");
const historyPanel = byId("history-panel");
const result = byId("decision-result");
const cards = byId("decision-cards");
const themeButton = byId("theme");
const root = document.documentElement;
let active = newConversation();
let controller = null;
let deletion = null;
let errorInput = null;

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

function error(message = "", input = null) {
  errorInput = input;
  const notice = byId("error");
  notice.textContent = message;
  notice.hidden = !message;
  if (message) notice.scrollIntoView({ block: "nearest" });
}

function checkLength(input) {
  const notice = byId(input === question ? "question-limit" : "follow-up-limit");
  const length = Array.from(input.value).length;
  const over = length > 4000;
  notice.hidden = length < 3600;
  notice.textContent = notice.hidden ? "" : over
    ? "4,000자까지 보낼 수 있습니다. " + (length - 4000).toLocaleString("ko-KR") + "자를 줄여 주세요."
    : length.toLocaleString("ko-KR") + " / 4,000자";
  notice.classList.toggle("over", over);
  input.setAttribute("aria-invalid", String(over));
  return !over;
}

function protectDraft(action, run, replacement = null) {
  const draft = active.turns.length ? follow.value.trim() : hasQuestionDraft() ? question.value.trim() : "";
  if (!draft || draft === replacement) {
    run();
    return;
  }
  byId("change-title").textContent = "작성 중인 질문을 지울까요?";
  byId("change-detail").textContent = replacement ? "다음 질문으로 바뀝니다.\n" + replacement : draft;
  confirmChange.querySelector("[value=confirm]").textContent = action;
  confirmChange.returnValue = "";
  confirmChange.onclose = () => {
    confirmChange.onclose = null;
    if (confirmChange.returnValue === "confirm") run();
  };
  confirmChange.showModal();
}

function showStorageError(reason, fallback) {
  if (reason instanceof HistoryFormatError) {
    error("기록 형식을 읽을 수 없어 저장할 수 없습니다. 기존 기록은 그대로 유지됩니다.");
  } else if (reason?.name === "QuotaExceededError") {
    error("브라우저 저장 공간이 부족해 기록을 저장할 수 없습니다.");
  } else {
    error(fallback);
  }
}

function sizeHeading() {
  if (result.hidden) return;
  const expanded = toggleQuestion.getAttribute("aria-expanded") === "true";
  heading.classList.toggle("collapsed", !expanded);
  toggleQuestion.hidden = !expanded && heading.scrollHeight <= heading.clientHeight + 1;
  toggleQuestion.textContent = expanded ? "질문 접기" : "질문 전체 보기";
}
toggleQuestion.addEventListener("click", () => {
  toggleQuestion.setAttribute("aria-expanded", String(toggleQuestion.getAttribute("aria-expanded") !== "true"));
  sizeHeading();
  if (toggleQuestion.getAttribute("aria-expanded") === "false") heading.scrollIntoView({ block: "nearest" });
});
document.querySelector(".skip-link").addEventListener("click", event => {
  event.preventDefault();
  byId("workspace").focus();
});

function show(panel) {
  for (const section of [historyPanel, byId("question-panel"), result]) {
    section.hidden = panel !== section;
  }
  byId("open-history").setAttribute("aria-expanded", String(panel === historyPanel));
}

function setFollow(value) {
  follow.value = value;
  follow.dispatchEvent(new Event("input", { bubbles: true }));
  follow.focus();
}

function continueFrom(record, value = "") {
  active = newConversation();
  active.turns = recordTurns(record);
  active.recordId = record.id;
  active.fromRecord = true;
  active.omitted = record.omitted;
  active.choices = suggestions(record.suggestedFollowups);
  history.replaceState(null, "", "#question");
  renderResult();
  setFollow(value);
}

function renderResult(record = null) {
  const turns = record ? recordTurns(record) : active.turns;
  const choices = record ? suggestions(record.suggestedFollowups) : active.choices;
  show(result);
  heading.textContent = turns[0].question;
  toggleQuestion.setAttribute("aria-expanded", "false");
  sizeHeading();
  cards.replaceChildren();
  turns.forEach((turn, index) => {
    if (index === 1 && (record || active).omitted) {
      cards.append(Object.assign(document.createElement("p"), {
        className: "record-note", textContent: "중간 문답 생략 · 첫 질문과 마지막 후속 질문만 저장했습니다.",
      }));
    }
    appendTurn(cards, turn, index === 0);
  });
  const metrics = byId("workflow-metrics");
  metrics.hidden = !!record || !active.metrics;
  if (!metrics.hidden) metrics.textContent = active.metrics;
  byId("history-detail").hidden = !record;
  byId("follow-up-form").hidden = !!record;
  byId("follow-up-limit").hidden = true;
  if (!record) checkLength(follow);
  showSaveNotice();
  if (record) {
    const created = historyDate(record.createdAt);
    const updated = historyDate(record.updatedAt);
    byId("history-detail-date").textContent = created === updated
      ? created : "처음 저장 " + created + " · 수정 " + updated;
    byId("return-active-decision").hidden = !active.turns.length;
    byId("continue-history").onclick = () => protectDraft("이어 쓰기", () => continueFrom(record));
  }
  byId("follow-up-suggestions").replaceChildren(...choices.map(text => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.textContent = text;
    chip.addEventListener("click", () => protectDraft("질문 교체", () => {
      if (record) continueFrom(record, text);
      else setFollow(text);
    }, text));
    return chip;
  }));
  fitHeight(follow);
}

function showSaveNotice() {
  const notice = byId("save-notice");
  notice.hidden = byId("follow-up-form").hidden || (active.save && !active.fromRecord && active.turns.length < 2);
  notice.textContent = active.save
    ? "추가 질문을 보내면 같은 기록을 갱신합니다. 첫 문답과 마지막 후속 문답만 보관합니다."
    : "최근 기록에서 삭제된 대화입니다. 이후 답변은 저장되지 않습니다.";
}

function route() {
  if (controller) return;
  error();
  const hash = location.hash;
  if (hash === "#history" || hash.startsWith("#history/")) {
    let records;
    try {
      records = readRecords();
    } catch (reason) {
      show(historyPanel);
      renderHistory([]);
      byId("history-empty").hidden = true;
      showStorageError(reason, "기록을 읽을 수 없습니다. 브라우저 저장소를 확인해 주세요.");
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
  byId("delete-target").textContent = record
    ? [record.firstQuestion, record.latestFollowup?.question, historyDate(record.updatedAt)].filter(Boolean).join("\n")
    : "삭제한 기록은 복구할 수 없습니다.";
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
  } catch (reason) {
    showStorageError(reason, "기록을 삭제하지 못했습니다. 브라우저 저장소를 확인해 주세요.");
  }
});
byId("history-list").addEventListener("click", event => {
  const button = event.target.closest("[data-delete-history-id]");
  if (!button) return;
  try {
    const record = readRecords().find(item => item.id === button.dataset.deleteHistoryId);
    if (record) askDeletion(record);
    else route();
  } catch (reason) {
    showStorageError(reason, "기록을 읽지 못했습니다. 브라우저 저장소를 확인해 주세요.");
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
      showSaveNotice();
    } catch (reason) {
      showStorageError(reason, "답변을 기록에 저장하지 못했습니다. 브라우저 저장소를 확인해 주세요.");
    }
  }
}

async function submit(input) {
  if (controller) return;
  const asked = input.value.trim();
  if (!checkLength(input)) {
    input.focus();
    return;
  }
  const missing = !asked ? "질문을 입력해 주세요." : input === question ? missingTemplateInput() : "";
  if (missing) {
    input.focus();
    error(missing, input);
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
    error(failure, input);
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
  input.addEventListener("input", () => {
    if (errorInput === input) error();
    checkLength(input);
    fitHeight(input);
  });
  input.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
      event.preventDefault();
      input.form.requestSubmit();
    }
  });
}
window.addEventListener("resize", () => {
  sizeHeading();
  fitHeight(result.hidden ? question : follow);
});
document.querySelector("[data-new-decision]").addEventListener("click", event => {
  event.preventDefault();
  protectDraft("새 질문", () => {
    active = newConversation();
    question.value = follow.value = "";
    checkLength(question);
    checkLength(follow);
    resetTemplate();
    cards.replaceChildren();
    history.replaceState(null, "", "#question");
    route();
    question.focus();
  });
});
document.querySelector(".brand").addEventListener("click", event => {
  if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  protectDraft("홈으로 이동", () => location.assign("/"));
});
route();
