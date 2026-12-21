import { useCallback, useEffect, useState } from "react";

/** Carrega dados de uma função async(signal). Recarrega quando `deps` mudam. */
export default function useApi(fn, deps, { enabled = true } = {}) {
  const [state, setState] = useState({ data: null, error: null, loading: enabled });
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!enabled) return;
    const ctrl = new AbortController();
    Promise.resolve().then(() => !ctrl.signal.aborted && setState((s) => ({ ...s, loading: true, error: null })));
    fn(ctrl.signal)
      .then((data) => !ctrl.signal.aborted && setState({ data, error: null, loading: false }))
      .catch((error) => {
        if (error?.name !== "AbortError" && !ctrl.signal.aborted) setState({ data: null, error, loading: false });
      });
    return () => ctrl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, enabled, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}
