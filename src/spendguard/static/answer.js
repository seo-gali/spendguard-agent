function appendAnswerInline(parent, text) {
  const markup = /\*\*([^*]+)\*\*|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g;
  let position = 0;
  for (const match of text.matchAll(markup)) {
    parent.append(document.createTextNode(text.slice(position, match.index)));
    if (match[1]) {
      const strong = document.createElement("strong");
      strong.textContent = match[1];
      parent.append(strong);
    } else {
      const link = document.createElement("a");
      link.href = match[3];
      link.target = "_blank";
      link.rel = "noreferrer noopener";
      link.textContent = match[2];
      parent.append(link);
    }
    position = match.index + match[0].length;
  }
  parent.append(document.createTextNode(text.slice(position)));
}

function renderAnswer(text) {
  const body = document.createElement("div");
  body.className = "answer-body";
  const lines = String(text).trim().split(/\r?\n/);
  let list = null;
  let paragraph = null;
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    const trimmed = line.trim();
    if (!trimmed) {
      list = null;
      paragraph = null;
      continue;
    }
    if (trimmed.startsWith("|") && /^\|[\s:|-]+$/.test((lines[index + 1] || "").trim())) {
      list = null;
      paragraph = null;
      const wrapper = document.createElement("div");
      wrapper.className = "answer-table-wrap";
      const table = document.createElement("table");
      const rows = [trimmed];
      index += 2;
      while (index < lines.length && lines[index].trim().startsWith("|")) {
        rows.push(lines[index].trim());
        index += 1;
      }
      index -= 1;
      for (const [rowIndex, row] of rows.entries()) {
        const tr = document.createElement("tr");
        for (const cell of row.replace(/^\||\|$/g, "").split("|")) {
          const element = document.createElement(rowIndex === 0 ? "th" : "td");
          if (!rowIndex) element.scope = "col";
          appendAnswerInline(element, cell.trim());
          tr.append(element);
        }
        table.append(tr);
      }
      wrapper.append(table);
      body.append(wrapper);
      continue;
    }
    const heading = trimmed.match(/^#{1,4}\s+(.+)$/);
    if (heading) {
      list = null;
      paragraph = null;
      const element = document.createElement("h3");
      appendAnswerInline(element, heading[1]);
      body.append(element);
      continue;
    }
    const bullet = trimmed.match(/^[-*]\s+(.+)$/);
    const numbered = trimmed.match(/^\d+[.)]\s+(.+)$/);
    if (bullet || numbered) {
      paragraph = null;
      const tag = bullet ? "ul" : "ol";
      if (!list || list.tagName.toLowerCase() !== tag) {
        list = document.createElement(tag);
        body.append(list);
      }
      const item = document.createElement("li");
      appendAnswerInline(item, (bullet || numbered)[1]);
      list.append(item);
      continue;
    }
    list = null;
    if (trimmed.startsWith("> ")) {
      paragraph = null;
      const quote = document.createElement("blockquote");
      appendAnswerInline(quote, trimmed.slice(2));
      body.append(quote);
      continue;
    }
    if (!paragraph) {
      paragraph = document.createElement("p");
      body.append(paragraph);
    } else {
      paragraph.append(document.createTextNode(" "));
    }
    appendAnswerInline(paragraph, trimmed);
  }
  return body;
}

export function appendTurn(container, turn, first) {
  if (!first) {
    const question = document.createElement("h2");
    question.className = "follow-up-question-card";
    question.textContent = turn.question;
    container.append(question);
  }
  const article = document.createElement("article");
  article.append(renderAnswer(turn.answer));
  const links = new Set([...article.querySelectorAll("a")].map(link => link.href));
  const sources = document.createElement("div");
  sources.className = "sources";
  for (const source of turn.sources || []) {
    if (typeof source?.url !== "string" || !/^https?:\/\//i.test(source.url)) continue;
    const link = document.createElement("a");
    link.href = source.url;
    if (links.has(link.href)) continue;
    link.target = "_blank";
    link.rel = "noreferrer noopener";
    link.textContent = source.title || source.url;
    links.add(link.href);
    sources.append(link);
  }
  if (sources.childElementCount) {
    sources.prepend(Object.assign(document.createElement("strong"), { textContent: "출처" }));
    article.append(sources);
  }
  container.append(article);
}
