import { useOutletContext } from "react-router-dom";
import LoadingSkeleton from "../components/LoadingSkeleton";
import { ErrorState } from "../components/StateMessage";
import useApi from "../hooks/useApi";
import { api } from "../services/api";

export default function Review() {
  const { login } = useOutletContext();
  const { data, error, loading, reload } = useApi((s) => api.review(login, s), [login]);
  if (loading) return <LoadingSkeleton />;
  if (error) return <ErrorState error={error} onRetry={reload} />;

  return (
    <div className="stack">
      <section className="glass card">
        <div className="score-head">
          <div className="score-ring" role="img" aria-label={`Nota ${data.score} de 100`}><strong>{data.score}</strong><span>/100</span></div>
          <div><h2>Revisão do perfil</h2><p className="muted small">{data.note}</p></div>
        </div>
        {data.suggestions.length > 0 && (
          <>
            <h3>Próximos passos</h3>
            <ol className="popular">{data.suggestions.map((s) => <li key={s}>{s}</li>)}</ol>
          </>
        )}
      </section>
      <section className="glass card">
        <h2>Critérios</h2>
        <ul className="criteria-list">
          {data.checks.map((c) => (
            <li key={c.id} className={c.ok ? "ok" : "miss"}>
              <div className="lang-row"><span>{c.label}</span><span className="muted">{c.points}/{c.max}</span></div>
              <div className="bar" role="presentation"><div className="bar-fill" style={{ width: `${(c.points / c.max) * 100 || 0}%` }} /></div>
              <p className="muted small">{c.evidence}</p>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
