import { useState } from "react";
import { useOutletContext } from "react-router-dom";
import AiPanel from "../components/AiPanel";
import LoadingSkeleton from "../components/LoadingSkeleton";
import { ErrorState } from "../components/StateMessage";
import StatCard from "../components/StatCard";
import Icon from "../components/Icon";
import useApi from "../hooks/useApi";
import { api } from "../services/api";
import { downloadFile, formatDay, signed } from "../utils/formatters";

export default function Reports() {
  const { login } = useOutletContext();
  const [period, setPeriod] = useState("month");
  const { data, error, loading, reload } = useApi((s) => api.report(login, period, s), [login, period]);
  if (loading) return <LoadingSkeleton />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  const t = data.totals;

  return (
    <div className="stack">
      <div className="filters">
        <h2>Relatório de evolução</h2>
        <select value={period} onChange={(e) => setPeriod(e.target.value)} aria-label="Período">
          <option value="month">Últimos 30 dias</option><option value="quarter">Últimos 90 dias</option>
        </select>
        <button className="btn ghost" onClick={() => downloadFile(`relatorio-${login}-${period}.md`, data.markdown, "text/markdown")}>Baixar Markdown</button>
      </div>
      <p className="muted small">{formatDay(data.start)} a {formatDay(data.end)}</p>
      <div className="grid-3">
        <StatCard icon={<Icon name="analytics" size={22} />} label="Dias ativos" value={t.active_days} detail={`${t.events} eventos públicos`} />
        <StatCard icon={<Icon name="repos" size={22} />} label="Commits" value={t.commits} detail={`${t.pushes} pushes`} />
        <StatCard icon={<Icon name="repo" size={22} />} label="Novos repositórios" value={t.new_repos} detail={`${t.repos_with_push} com push`} />
      </div>
      {data.delta ? (
        <section className="glass card">
          <h2>Variação ({formatDay(data.delta.from)} a {formatDay(data.delta.to)})</h2>
          <ul className="kv">
            <li><span>Estrelas</span><strong>{signed(data.delta.stars)}</strong></li>
            <li><span>Seguidores</span><strong>{signed(data.delta.followers)}</strong></li>
            <li><span>Repositórios</span><strong>{signed(data.delta.repos)}</strong></li>
          </ul>
        </section>
      ) : <p className="notice">{data.history_note}</p>}
      <AiPanel title="Narrativa do período" label="Gerar narrativa com IA" body={{ login, kind: "report", period }} />
    </div>
  );
}
