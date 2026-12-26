const KEY = "spendguard:decision-history:v1";
const LIMIT = 30;

export function suggestions(values) {
  return Array.isArray(values) ? values.filter(value => typeof value === "string" && value.trim()).slice(0, 3) : [];
}

export function readRecords() {
  const records = JSON.parse(localStorage.getItem(KEY) || "[]");
  if (!Array.isArray(records)) throw new Error("Invalid decision history");
  return records.filter(record => record && typeof record.id === "string"
    && typeof record.firstQuestion === "string" && typeof record.answer === "string").slice(0, LIMIT);
}

function historyTitle(questionText) {
  const line = questionText.split(/\r?\n/).map((item) => item.trim()).find(Boolean) || "소비 판단";
  const characters = Array.from(line);
  return characters.length > 52 ? `${characters.slice(0, 52).join("")}…` : line;
}

export function historyDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return `${date.getFullYear()}.${String(date.getMonth() + 1).padStart(2, "0")}.${String(date.getDate()).padStart(2, "0")}`;
}

export function saveRecord(id, turns, choices) {
  const now = new Date().toISOString();
  const records = readRecords();
  const previous = records.find(record => record.id === id);
  if (id && !previous) return null;
  const first = turns[0];
  const latest = turns.at(-1);
  const record = {
    id: id || crypto.randomUUID(),
    title: historyTitle(first.question),
    firstQuestion: first.question,
    answer: first.answer,
    suggestedFollowups: choices,
    sources: (latest.sources?.length ? latest.sources : previous?.sources || []).slice(0, 12),
    latestFollowup: turns.length > 1 ? { question: latest.question, answer: latest.answer } : null,
    createdAt: previous?.createdAt || now,
    updatedAt: now,
  };
  const next = [record, ...records.filter(entry => entry.id !== id)].slice(0, LIMIT);
  localStorage.setItem(KEY, JSON.stringify(next));
  return record.id;
}

export function recordTurns(record) {
  const turns = [{ question: record.firstQuestion, answer: record.answer }];
  const latest = record.latestFollowup;
  if (typeof latest?.question === "string" && typeof latest.answer === "string") {
    turns.push({ question: latest.question, answer: latest.answer });
  }
  if (Array.isArray(record.sources)) turns.at(-1).sources = record.sources;
  return turns;
}

export function deleteRecord(id) {
  if (id) localStorage.setItem(KEY, JSON.stringify(readRecords().filter(record => record.id !== id)));
  else localStorage.removeItem(KEY);
}

export function renderHistory(records) {
  document.querySelector("#history-empty").hidden = records.length > 0;
  document.querySelector("#clear-history").hidden = records.length === 0;
  document.querySelector("#history-list").replaceChildren(...records.map(record => {
    const item = document.createElement("article");
    const open = document.createElement("a");
    open.dataset.historyId = record.id;
    open.href = "#history/" + encodeURIComponent(record.id);
    const title = record.title || historyTitle(record.firstQuestion);
    const date = record.updatedAt || record.createdAt;
    const summary = typeof record.latestFollowup?.answer === "string" ? record.latestFollowup.answer : record.answer;
    const preview = summary.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
      .replace(/^[ \t|:-]+$/gm, "").replace(/[#*|>]/g, " ").replace(/\s+/g, " ").trim();
    open.append(
      Object.assign(document.createElement("strong"), { textContent: title }),
      Object.assign(document.createElement("time"), { textContent: historyDate(date), dateTime: date }),
      Object.assign(document.createElement("span"), { textContent: preview.slice(0, 130) }),
    );
    const remove = document.createElement("button");
    remove.type = "button";
    remove.dataset.deleteHistoryId = record.id;
    remove.textContent = "삭제";
    remove.setAttribute("aria-label", title + " 기록 삭제");
    item.append(open, remove);
    return item;
  }));
}
