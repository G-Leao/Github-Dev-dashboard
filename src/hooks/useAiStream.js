import { useCallback, useRef, useState } from "react";
import { streamAsk } from "../services/aiApi";

const EMPTY = { status: "idle", stage: null, text: "", error: null, cached: false, truncated: false, info: null };

/** Executa uma análise com streaming. status: idle | running | done | error | cancelled */
export default function useAiStream() {
  const [state, setState] = useState(EMPTY);
  const ctrl = useRef(null);

  const run = useCallback(async (body) => {
    ctrl.current?.abort();
    const c = new AbortController();
    ctrl.current = c;
    let text = "";
    setState({ ...EMPTY, status: "running", stage: "context" });
    try {
      await streamAsk(body, {
        signal: c.signal,
        onEvent: (name, data) => {
          if (name === "stage") setState((s) => ({ ...s, stage: data.name }));
          else if (name === "delta") {
            text += data.text;
            setState((s) => ({ ...s, text }));
          } else if (name === "done")
            setState((s) => ({ ...s, status: "done", cached: data.cached, truncated: data.truncated, info: data }));
          else if (name === "error")
            setState((s) => ({ ...s, status: "error", error: { code: data.code, message: data.message } }));
        },
      });
      setState((s) => (s.status === "running" ? { ...s, status: text ? "done" : "error", error: text ? null : { code: "EMPTY", message: "Resposta vazia." } } : s));
      return text;
    } catch (err) {
      if (err.name === "AbortError") setState((s) => ({ ...s, status: "cancelled" }));
      else setState((s) => ({ ...s, status: "error", error: { code: err.code || "ERROR", message: err.message } }));
      return text;
    }
  }, []);

  const cancel = useCallback(() => ctrl.current?.abort(), []);
  const reset = useCallback(() => {
    ctrl.current?.abort();
    setState(EMPTY);
  }, []);
  return { ...state, run, cancel, reset };
}
