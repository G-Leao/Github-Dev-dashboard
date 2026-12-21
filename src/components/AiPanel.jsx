import Answer from "./Answer";
import { AiMeta, AiProgress } from "./AiStatus";
import { aiErrorText } from "../utils/aiErrors";
import { LoginNeeded } from "./AuthMenu";
import { useAuth } from "../context/auth";
import useAiStream from "../hooks/useAiStream";

/** Análise de IA de um clique para um contexto fixo (repositório, comparação, relatório...). */
export default function AiPanel({ body, label = "Analisar com IA", title = "Análise com IA" }) {
  const { user, loading } = useAuth();
  const ai = useAiStream();
  if (loading) return null;
  if (!user) return <LoginNeeded>A análise com IA exige uma conta, para limitar o uso diário.</LoginNeeded>;

  return (
    <section className="glass card terminal" aria-label={title}>
      <div className="term-bar">
        <span className="term-title">{title}</span>
        <button className="btn" disabled={ai.status === "running"} onClick={() => ai.run(body)}>
          {ai.status === "idle" ? label : "Gerar novamente"}
        </button>
      </div>
      <div className="term-log" aria-live="polite">
        {ai.status === "idle" && <p className="muted term-hint">A IA interpreta números já calculados pelo sistema; ela não vê o código.</p>}
        {ai.text && <Answer text={ai.text} />}
        <AiProgress status={ai.status} stage={ai.stage} onCancel={ai.cancel} />
        {ai.status === "cancelled" && <p className="muted small">Análise cancelada.</p>}
        {ai.status === "error" && (
          <p className="term-error" role="alert"><span aria-hidden="true">!</span>{aiErrorText(ai.error)}</p>
        )}
        {ai.status === "done" && <AiMeta cached={ai.cached} truncated={ai.truncated} info={ai.info} />}
      </div>
    </section>
  );
}
