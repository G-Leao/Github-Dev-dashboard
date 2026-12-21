// Streaming SSE da análise de IA. O servidor monta o contexto: o cliente só manda o que perguntar.
import { ApiError, toApiError } from "./api";

/** Separa um buffer SSE em eventos completos. Devolve [eventos, resto]. */
export function parseSse(buffer) {
  const parts = buffer.split("\n\n");
  const rest = parts.pop();
  const events = [];
  for (const block of parts) {
    let name = "message";
    let data = "";
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) name = line.slice(6).trim();
      else if (line.startsWith("data:")) data += line.slice(5).trim();
    }
    if (!data) continue;
    try {
      events.push([name, JSON.parse(data)]);
    } catch {
      /* bloco inválido: ignora */
    }
  }
  return [events, rest];
}

export async function streamAsk(body, { signal, onEvent }) {
  let response;
  try {
    response = await fetch("/api/v1/ai/ask", {
      method: "POST",
      signal,
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch (err) {
    if (err.name === "AbortError") throw err;
    throw new ApiError("NETWORK", "Não foi possível falar com o servidor.");
  }
  if (!response.ok) throw await toApiError(response);

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const [events, rest] = parseSse(buffer);
    buffer = rest;
    events.forEach(([name, data]) => onEvent(name, data));
  }
}
