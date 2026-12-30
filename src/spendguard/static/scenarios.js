const scenarioDefinitions = [
  { id: "price-comparison", group: "사기 전에", label: "최저가 비교", promptTemplate: "[제품명]을 사려고 해. 같은 제품뿐 아니라 비슷한 대안까지 찾아서 가격과 조건을 비교해줘.", inputHints: ["제품명"], icon: "tag" },
  { id: "impulse-purchase", group: "사기 전에", label: "충동구매 방지", promptTemplate: "[제품명]을 [가격]원에 살까 고민 중이야. 얼마나 자주 쓸지, 대체할 방법은 없는지, 이 돈을 다른 데 썼을 때까지 고려해서 사도 괜찮은지 따져줘.", inputHints: ["제품명", "가격"], icon: "pause" },
  { id: "purchase-review", group: "사기 전에", label: "구매 전 최종 심사", promptTemplate: "[제품명]을 [가격]원에 사려고 해. 지금 사는 것과 기다리는 것, 중고로 사는 것, 다른 제품을 고르는 것까지 비교해서 비용 면에서 어떤 차이가 있는지 보여줘.", inputHints: ["제품명", "가격"], icon: "shield" },
  { id: "subscription-audit", group: "매달 새는 돈", label: "구독료 다이어트", promptTemplate: "결제 중인 구독 목록을 아래에 붙여넣을게. 기능이 겹치거나 거의 쓰지 않는 서비스를 찾아서 무엇부터 정리하면 좋을지 알려줘.", inputHints: ["구독 목록"], icon: "repeat" },
  { id: "mobile-plan", group: "매달 새는 돈", label: "통신비 점검", promptTemplate: "현재 요금제와 월 데이터 사용량을 줄게. 필요 이상으로 내고 있는 비용이 있는지 보고, 더 맞는 요금제가 있는지 비교해줘.", inputHints: ["요금제", "데이터 사용량"], icon: "signal" },
  { id: "insurance-overlap", group: "매달 새는 돈", label: "보험 중복 찾기", promptTemplate: "가입한 보험의 보장 내용과 보험료를 아래에 붙여넣을게. 서로 겹치는 보장과 필요 이상으로 많이 들어간 부분이 있는지 구분해줘.", inputHints: ["보험 보장 내용", "보험료"], icon: "shield" },
  { id: "annual-leaks", group: "매달 새는 돈", label: "연간 새는 돈 찾기", promptTemplate: "최근 3개월 지출내역을 아래에 붙여넣을게. 만족도는 거의 떨어뜨리지 않으면서 줄일 수 있는 지출을 찾아서 1년 기준 절감액을 계산해줘.", inputHints: ["최근 3개월 지출내역"], icon: "wallet" },
  { id: "installment", group: "큰돈 계산", label: "할부 vs 일시불", promptTemplate: "[가격]원짜리 제품을 [금리]%로 [개월]개월 할부하려고 해. 일시불과 비교해서 실제로 얼마를 더 내는지 계산해줘.", inputHints: ["가격", "금리", "개월"], icon: "calculator" },
  { id: "refinance", group: "큰돈 계산", label: "대출 갈아타기 계산", promptTemplate: "대출잔액 [잔액]원, 현재 금리 [금리]%, 남은 기간 [기간]이야. 금리를 [새 금리]%로 낮췄을 때 총이자가 얼마나 줄어드는지 계산해줘.", inputHints: ["잔액", "현재 금리", "남은 기간", "새 금리"], icon: "swap" },
  { id: "car-ownership", group: "큰돈 계산", label: "자동차 유지비 계산", promptTemplate: "[차량]을 보유하면 보험료, 세금, 연료비, 정비비, 감가상각까지 포함해서 앞으로 5년 동안 실제로 얼마가 드는지 계산해줘.", inputHints: ["차량"], icon: "car" },
  { id: "card-benefits", group: "생활비 줄이기", label: "카드 혜택 최적화", promptTemplate: "최근 한 달 소비내역을 아래에 붙여넣을게. 내 지출 패턴에서 실제로 받을 수 있는 카드 혜택을 비교하고 어디서 가장 많이 아낄 수 있는지 계산해줘.", inputHints: ["최근 한 달 소비내역"], icon: "card" },
  { id: "grocery-budget", group: "생활비 줄이기", label: "장보기 예산 절감", promptTemplate: "일주일 식비는 [예산]원이고 [인원]명이 먹어. 재료를 최대한 돌려 쓰면서 예산 안에서 장볼 목록과 식단을 짜줘.", inputHints: ["예산", "인원"], icon: "basket" },
  { id: "travel-budget", group: "생활비 줄이기", label: "여행비 최적화", promptTemplate: "[여행지]로 [기간] 동안 여행할 거야. 여행 만족도는 크게 떨어뜨리지 않으면서 항공, 숙박, 교통, 식비를 줄일 수 있는 방법을 찾아줘.", inputHints: ["여행지", "기간"], icon: "plane" },
  { id: "quote-audit", group: "계약하기 전에", label: "견적서 바가지 체크", promptTemplate: "받은 견적 내용을 아래에 붙여넣을게. 가격이 유독 높아 보이는 항목, 꼭 필요한 항목, 빼거나 조정해볼 만한 항목을 구분해줘.", inputHints: ["견적 내용"], icon: "receipt" },
  { id: "price-negotiation", group: "계약하기 전에", label: "가격 협상 준비", promptTemplate: "[상품/서비스] 계약을 앞두고 있어. 가격이나 조건에서 협상해볼 만한 부분을 찾아주고, 실제로 어떻게 말하면 좋을지도 써줘.", inputHints: ["상품/서비스"], icon: "handshake" },
];

const iconShapes = {
  tag: [["path", { d: "M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L3 13V4h9l8.6 8.6a.6.6 0 0 1 0 .8Z" }], ["circle", { cx: "7.5", cy: "8.5", r: "1" }]],
  pause: [["circle", { cx: "12", cy: "12", r: "8.5" }], ["path", { d: "M10 9v6m4-6v6" }]],
  shield: [["path", { d: "M12 2.8 19 5.6v5.7c0 4.5-3 8.5-7 9.9-4-1.4-7-5.4-7-9.9V5.6l7-2.8Z" }], ["path", { d: "m8.7 11.9 2.1 2.1 4.5-4.7" }]],
  repeat: [["path", { d: "M17 2.5A9.5 9.5 0 1 0 21.5 12" }], ["path", { d: "M17 2.5v5h-5M7 21.5v-5h5" }]],
  signal: [["path", { d: "M4.5 18.5a10.6 10.6 0 0 1 15 0M7.5 15.5a6.4 6.4 0 0 1 9 0M10.5 12.5a2.1 2.1 0 0 1 3 0" }], ["path", { d: "M12 19.5h.01" }]],
  wallet: [["path", { d: "M3 7.5h18v11H3zM16 12h5M7 7.5V5.8A2.8 2.8 0 0 1 9.8 3h4.4A2.8 2.8 0 0 1 17 5.8v1.7" }], ["circle", { cx: "16", cy: "13", r: "1" }]],
  calculator: [["rect", { x: "4", y: "2.5", width: "16", height: "19", rx: "2" }], ["path", { d: "M7.5 6.5h9M8 11h.01M12 11h.01M16 11h.01M8 15h.01M12 15h.01M16 15h.01" }]],
  swap: [["path", { d: "M7 7h12l-3-3m3 3-3 3M17 17H5l3 3m-3-3 3-3" }]],
  car: [["path", { d: "m5 16 1.5-6h11L19 16M4 16h16v3H4zM7 19v2m10-2v2" }], ["circle", { cx: "7.5", cy: "16.5", r: ".8" }], ["circle", { cx: "16.5", cy: "16.5", r: ".8" }]],
  card: [["rect", { x: "3", y: "5", width: "18", height: "14", rx: "2" }], ["path", { d: "M3 9h18M7 15h3" }]],
  basket: [["path", { d: "M4 9h16l-1.4 10H5.4L4 9ZM9 9l3-5 3 5M8 13h.01m4 0h.01m4 0h.01" }]],
  plane: [["path", { d: "m3 11 18-7-6 16-3-6-6-3Z" }], ["path", { d: "m12 14 3-3" }]],
  receipt: [["path", { d: "M6 2.5h12v19l-2-1.4-2 1.4-2-1.4-2 1.4-2-1.4-2 1.4v-19Z" }], ["path", { d: "M9 7h6M9 11h6M9 15h4" }]],
  handshake: [["path", { d: "m8 12 2.2 2.2a1.7 1.7 0 0 0 2.4 0l1.5-1.5a1.7 1.7 0 0 0 0-2.4L12 8.2a2.3 2.3 0 0 0-3.2 0L7.5 9.5" }], ["path", { d: "m4 9 3-3 3 3m7 6 1.5 1.5 2-2-3-3" }]],
};

function createScenarioIcon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "scenario-icon");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  for (const [tag, attributes] of iconShapes[name] || iconShapes.tag) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [attribute, value] of Object.entries(attributes)) node.setAttribute(attribute, value);
    svg.append(node);
  }
  return svg;
}

const container = document.querySelector("#scenario-groups");
const question = document.querySelector("#question");
const guidance = document.querySelector("#template-guidance");
const groups = [...new Set(scenarioDefinitions.map(item => item.group))];
const tabs = document.createElement("div");
const panel = document.createElement("div");
let active = null;
let replacingAll = false;

export function fitHeight(input) {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 320) + "px";
}

function highlight() {
  for (const card of panel.children) {
    card.setAttribute("aria-pressed", String(card.dataset.scenarioId === active?.id));
  }
}

function moveToField(back = false) {
  const fields = [...question.value.matchAll(/\[[^\]\n]+\]/g)];
  const next = back
    ? fields.findLast(match => match.index < question.selectionStart)
    : fields.find(match => match.index >= question.selectionEnd);
  if (!next) return false;
  question.setSelectionRange(next.index, next.index + next[0].length);
  return true;
}

function showHints() {
  guidance.hidden = !active;
  guidance.textContent = active ? active.inputHints.join(" · ") : "";
  if (active && !active.promptTemplate.includes("[")) guidance.append(" · 줄바꿈 Shift+Enter");
}

function cancelReplacement() {
  if (guidance.querySelector("button")) showHints();
}

export function resetTemplate() {
  active = null;
  highlight();
  showHints();
}

export function hasQuestionDraft() {
  const draft = question.value.trim();
  return !!draft && draft !== active?.promptTemplate;
}

export function missingTemplateInput() {
  if (!active) return "";
  const slots = active.promptTemplate.match(/\[[^\]\n]+\]/g);
  if (!slots) {
    return hasQuestionDraft() ? "" : active.inputHints.join(" · ") + " 내용을 추가해 주세요.";
  }
  const missing = slots.find(slot => question.value.includes(slot));
  if (!missing) return "";
  const start = question.value.indexOf(missing);
  question.setSelectionRange(start, start + missing.length);
  return missing + " 부분을 채우거나 지워 주세요.";
}

function apply(scenario) {
  active = scenario;
  question.value = scenario.promptTemplate + (scenario.promptTemplate.includes("[") ? "" : "\n");
  question.dispatchEvent(new Event("input", { bubbles: true }));
  showHints();
  highlight();
  question.focus();
  question.setSelectionRange(0, 0);
  if (!moveToField()) question.setSelectionRange(question.value.length, question.value.length);
}

function select(scenario) {
  if (!hasQuestionDraft()) {
    apply(scenario);
    return;
  }
  const replace = document.createElement("button");
  replace.type = "button";
  replace.textContent = scenario.label + " 양식으로 교체";
  replace.addEventListener("click", () => apply(scenario));
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.textContent = "취소";
  cancel.className = "quiet";
  cancel.addEventListener("click", () => {
    cancelReplacement();
    question.focus();
  });
  guidance.replaceChildren(replace, cancel);
  guidance.hidden = false;
  replace.focus();
}

function showGroup(tab) {
  cancelReplacement();
  for (const button of tabs.children) {
    button.setAttribute("aria-selected", String(button === tab));
    button.tabIndex = button === tab ? 0 : -1;
  }
  panel.setAttribute("aria-labelledby", tab.id);
  panel.replaceChildren();
  for (const scenario of scenarioDefinitions.filter(item => item.group === tab.dataset.scenarioGroup)) {
    const card = document.createElement("button");
    card.className = "scenario-card";
    card.type = "button";
    card.dataset.scenarioId = scenario.id;
    card.append(createScenarioIcon(scenario.icon),
      Object.assign(document.createElement("strong"), { textContent: scenario.label }),
      Object.assign(document.createElement("small"), { textContent: scenario.inputHints.join(" · ") }));
    card.addEventListener("click", () => select(scenario));
    panel.append(card);
  }
  highlight();
}

tabs.className = "scenario-group-tabs";
tabs.setAttribute("role", "tablist");
tabs.setAttribute("aria-orientation", "vertical");
tabs.setAttribute("aria-label", "지출 유형");
panel.id = "scenario-list";
panel.setAttribute("role", "tabpanel");
groups.forEach((group, index) => {
  const tab = document.createElement("button");
  tab.id = "category-" + index;
  tab.type = "button";
  tab.dataset.scenarioGroup = group;
  tab.setAttribute("role", "tab");
  tab.setAttribute("aria-controls", panel.id);
  tab.textContent = group;
  tab.addEventListener("click", () => showGroup(tab));
  tab.addEventListener("keydown", event => {
    const target = { ArrowDown: index + 1, ArrowUp: index - 1, Home: 0, End: groups.length - 1 }[event.key];
    if (target === undefined) return;
    event.preventDefault();
    const next = tabs.children[(target + groups.length) % groups.length];
    next.focus();
    showGroup(next);
  });
  tabs.append(tab);
});
container.append(tabs, panel);
showGroup(tabs.firstElementChild);

question.addEventListener("keydown", event => {
  if (event.key === "Tab" && active && moveToField(event.shiftKey)) event.preventDefault();
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && guidance.querySelector("button") && !question.closest("[hidden]")) {
    cancelReplacement();
    question.focus();
  }
});
question.addEventListener("beforeinput", () => {
  replacingAll = question.selectionStart === 0 && question.selectionEnd === question.value.length;
});
question.addEventListener("input", () => {
  cancelReplacement();
  if (replacingAll || !question.value.trim()) resetTemplate();
  replacingAll = false;
});
