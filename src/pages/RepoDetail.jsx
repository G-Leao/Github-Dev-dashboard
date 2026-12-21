import { Link, useParams } from "react-router-dom";
import AiPanel from "../components/AiPanel";
import LoadingSkeleton from "../components/LoadingSkeleton";
import { ErrorState } from "../components/StateMessage";
import LanguageChart from "../components/LanguageChart";
import StatCard from "../components/StatCard";
import Icon from "../components/Icon";
import useApi from "../hooks/useApi";
import { api } from "../services/api";
import { useFavorites } from "../context/favorites";
import { formatNumber, relativeDays } from "../utils/formatters";

export function HealthScore({ health }) {
  return (
    <section className="glass card">
      <div className="score-head">
        <div className="score-ring" role="img" aria-label={`Nota de saúde ${health.score} de 100`}><strong>{health.score}</strong><span>/100</span></div>
        <div><h2>Nota de saúde</h2><p className="muted small">Mede sinais estruturais do repositório, não a qualidade do código.</p></div>
      </div>
      {health.categories.map((c) => (
        <details key={c.name} className="criteria" open={c.points < c.max}>
          <summary><span>{c.name}</span><span className="muted">{c.points}/{c.max}</span></summary>
          <ul>
            {c.criteria.map((i) => (
              <li key={i.id} className={i.points >= i.max ? "ok" : "miss"}>
                <span>{i.label}</span><span className="muted small">{i.evidence} ({i.points}/{i.max})</span>
              </li>
            ))}
          </ul>
        </details>
      ))}
    </section>
  );
}

export default function RepoDetail() {
  const { owner, name } = useParams();
  const { data, error, loading, reload } = useApi((s) => api.repoAnalysis(owner, name, s), [owner, name]);
  const { isFavorite, toggle } = useFavorites();
  if (loading) return <LoadingSkeleton />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  const { repo, health, stack, signals } = data;

  return (
    <div className="stack">
      <p className="muted small"><Link to={`/u/${owner}`}>@{owner}</Link> / {repo.name}</p>
      <section className="glass card">
        <div className="repo-top">
          <h2>{repo.name}</h2>
          <button className={`fav ${isFavorite(repo.id) ? "on" : ""}`} aria-pressed={isFavorite(repo.id)}
            aria-label="Favoritar" onClick={() => toggle({ ...repo, owner })}><Icon name="star" filled={isFavorite(repo.id)} /></button>
        </div>
        <p className="muted">{repo.description || "Sem descrição."}</p>
        <a className="btn ghost" href={repo.html_url} target="_blank" rel="noreferrer">Ver no GitHub</a>
      </section>
      <div className="grid-3">
        <StatCard icon={<Icon name="star" size={22} />} label="Estrelas" value={formatNumber(repo.stars)} detail={`${formatNumber(repo.forks)} forks`} />
        <StatCard icon={<Icon name="evolution" size={22} />} label="Último push" value={relativeDays(repo.pushed_at)} detail={`${signals.commits_90d ?? "?"} commits em 90 dias`} />
        <StatCard icon={<Icon name="repo" size={22} />} label="Licença" value={data.license || "Nenhuma"} detail={`${repo.open_issues} issues abertas`} />
      </div>
      <div className="grid-2">
        <HealthScore health={health} />
        <section className="glass card">
          <h2>Stack detectada</h2>
          <LanguageChart data={stack.languages} />
          {[...stack.frameworks, ...stack.tools].length > 0 && (
            <p className="chips">{[...stack.frameworks, ...stack.tools].map((x) => <span key={x} className="chip">{x}</span>)}</p>
          )}
          <p className="muted small">Testes: {signals.has_tests ? "sim" : "não encontrados"} · CI: {signals.has_ci ? "sim" : "não encontrado"}
            {data.tree_truncated && " · árvore de arquivos truncada pelo GitHub"}</p>
        </section>
      </div>
      <AiPanel title="Revisão do repositório" label="Revisar com IA" body={{ login: owner, kind: "repo_review", repo: `${owner}/${name}` }} />
    </div>
  );
}
