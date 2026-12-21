import { STAGES } from "../utils/aiErrors";

export function AiProgress({ status, stage, onCancel }) {
  if (status !== "running") return null;
  return (
    <p className="term-label term-loading" role="status">
      {STAGES[stage] || "Processando"}<span className="term-cursor" />
      <button type="button" className="btn ghost" onClick={onCancel}>Cancelar</button>
    </p>
  );
}

export function AiMeta({ cached, truncated, info }) {
  return (
    <p className="muted small ai-meta">
      {cached && <span className="chip">análise salva</span>}
      {truncated && <span className="chip warn">resposta cortada pelo limite de tamanho</span>}
      {info?.tokens?.out != null && !cached && <span>{info.tokens.in} → {info.tokens.out} tokens</span>}
    </p>
  );
}
