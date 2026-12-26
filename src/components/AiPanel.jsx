import Answer from "./Answer";
import { AiMeta, AiProgress } from "./AiStatus";
import { aiErrorText } from "../utils/aiErrors";
import { LoginNeeded } from "./AuthMenu";
import { useAuth } from "../context/auth";
import useAiStream from "../hooks/useAiStream";
import useApi from "../hooks/useApi";
import { api } from "../services/api";

/**
 * Análise de IA de um clique para um contexto fixo (repositório, comparação, relatório...).
 *
 * `fallback` (opcional, Fase 3): conteúdo honesto sem IA — ex.: o resumo
 * determinístico da comparação. Ele aparece quando a IA não pode responder
 * (visitante deslogado, IA não configurada no servidor ou erro/cota na
 * geração), em vez de a tela mostrar só a mensagem de erro. Com a IA
 * disponível, fica recolhido num "ver resumo dos números".
 */
export default function AiPanel({ body, label = "Analisar com IA", title = "Análise com IA", fallback = null }) {
  const { user, loading } = useAuth();
  const ai = useAiStream();
  // Só pergunta a configuração quando há fallback para decidir; se a
  // consulta falhar, segue o fluxo normal e o erro do clique mostra o fallback.
  const quota = useApi(() => api.aiQuota(), [!!user], { enabled: !!user && !!fallback });
  if (loading) return fallback;
  if (!user) {
    return (
      <>
        {fallback}
        <LoginNeeded>A análise com IA exige uma conta, para limitar o uso diário.</LoginNeeded>
      </>
    );
  }

  const notConfigured = quota.data?.configured === false;
  const showFallback = !!fallback && (notConfigured || ai.status === "error");

  return (
    <>
      <section className="glass card terminal" aria-label={title}>
        <div className="term-bar">
          <span className="term-title">{title}</span>
          {!notConfigured && (
            <button className="btn" disabled={ai.status === "running"} onClick={() => ai.run(body)}>
              {ai.status === "idle" ? label : "Gerar novamente"}
            </button>
          )}
        </div>
        <div className="term-log" aria-live="polite">
          {notConfigured && (
            <p className="muted term-hint" role="status">
              A IA não está configurada neste servidor agora. Abaixo está o resumo calculado dos números, sem IA.
            </p>
          )}
          {ai.status === "idle" && !notConfigured && (
            <p className="muted term-hint">A IA interpreta números já calculados pelo sistema; ela não vê o código.</p>
          )}
          {ai.text && <Answer text={ai.text} />}
          <AiProgress status={ai.status} stage={ai.stage} onCancel={ai.cancel} />
          {ai.status === "cancelled" && <p className="muted small">Análise cancelada.</p>}
          {ai.status === "error" && (
            <p className="term-error" role="alert">
              <span aria-hidden="true">!</span>
              {aiErrorText(ai.error)}
              {fallback ? " Enquanto isso, o resumo dos números está abaixo." : ""}
            </p>
          )}
          {ai.status === "done" && <AiMeta cached={ai.cached} truncated={ai.truncated} info={ai.info} />}
        </div>
      </section>
      {showFallback && fallback}
      {!!fallback && !showFallback && ai.status !== "running" && (
        <details className="compare-summary-details">
          <summary>Ver o resumo dos números (sem IA)</summary>
          {fallback}
        </details>
      )}
    </>
  );
}
