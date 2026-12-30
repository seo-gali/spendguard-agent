const stages = {
  queued: "분석 대기 중",
  thinking: "질문 검토 중",
  searching: "현재 정보 확인 중",
  calculating: "비용 계산 중",
  writing: "답변 정리 중",
};

export async function requestDecision(question, turns, conversationId, signal, onStage) {
  const id = crypto.randomUUID();
  const history = (turns.length <= 6 ? turns : [turns[0], ...turns.slice(-5)])
    .map(turn => ({
      question: Array.from(turn.question).slice(0, 4000).join(""),
      answer: Array.from(turn.answer).slice(0, 12000).join(""),
    }));
  let polling = false;
  const timer = setInterval(async () => {
    if (polling || signal.aborted) return;
    polling = true;
    try {
      const response = await fetch("/api/decisions/progress/" + id, { signal, cache: "no-store" });
      if (response.ok) {
        const { stage } = await response.json();
        if (!signal.aborted && stages[stage]) onStage(stages[stage]);
      }
    } catch {
      // 일시적인 진행 조회 오류
    } finally {
      polling = false;
    }
  }, 3000);

  function send(thread) {
    return fetch("/api/decisions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, mode: "jev", history, conversation_id: thread, request_id: id }),
      signal,
    });
  }
  try {
    let response = await send(conversationId);
    if (conversationId && response.status === 404) response = await send(null);
    if (!response.ok) {
      const detail = (await response.json().catch(() => null))?.detail;
      if (response.status === 504 || detail?.code === "analysis_timeout") {
        throw new Error("분석 시간이 초과됐습니다. 다시 시도해 주세요.");
      }
      if (response.status === 429) {
        const reset = typeof detail?.reset_at === "string" && Date.parse(detail.reset_at);
        const when = reset ? new Intl.DateTimeFormat("ko-KR", {
          dateStyle: "medium", timeStyle: "short",
        }).format(reset) + " 이후에" : "한도가 초기화된 뒤";
        throw new Error("현재 사용 한도에 도달했습니다. " + when + " 다시 시도해 주세요.");
      }
      if (response.status === 409) throw new Error("이 대화에서 다른 질문을 분석하고 있습니다. 잠시 후 다시 시도해 주세요.");
      if (response.status === 503) throw new Error("분석 요청이 많습니다. 잠시 후 다시 시도해 주세요.");
      throw new Error("분석을 완료하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    }
    const data = await response.json();
    if (data.status !== "ready" || typeof data.answer !== "string" || !data.answer.trim()) {
      throw new Error("답변을 받지 못했습니다. 다시 시도해 주세요.");
    }
    return data;
  } catch (error) {
    if (error instanceof TypeError) throw new Error("서버에 연결할 수 없습니다. 연결을 확인한 뒤 다시 시도해 주세요.");
    if (error instanceof SyntaxError) throw new Error("답변을 읽지 못했습니다. 다시 시도해 주세요.");
    throw error;
  } finally {
    clearInterval(timer);
  }
}
