import { useState } from "react";
import { useOutletContext } from "react-router-dom";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import LoadingSkeleton from "../components/LoadingSkeleton";
import { ErrorState, StateMessage } from "../components/StateMessage";
import { axis, tooltipStyle } from "../components/ChartTheme";
import useApi from "../hooks/useApi";
import { api } from "../services/api";
import { formatDay } from "../utils/formatters";

function Series({ data, keyName, color, title }) {
  return (
    <section className="glass card">
      <h2>{title}</h2>
      <div className="chart small-chart">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 10, right: 14, bottom: 4, left: -8 }}>
            <CartesianGrid stroke="rgba(147,163,189,.12)" vertical={false} />
            <XAxis dataKey="date" {...axis} tickFormatter={(d) => d.slice(5)} />
            <YAxis allowDecimals={false} {...axis} axisLine={false} width={40} domain={["auto", "auto"]} />
            <Tooltip {...tooltipStyle} labelFormatter={formatDay} />
            <Line type="monotone" dataKey={keyName} stroke={color} strokeWidth={2.5} dot={data.length < 30} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}

export default function Evolution() {
  const { login } = useOutletContext();
  const [days, setDays] = useState(180);
  const { data, error, loading, reload } = useApi((s) => api.history(login, days, s), [login, days]);
  if (loading) return <LoadingSkeleton />;
  if (error) return <ErrorState error={error} onRetry={reload} />;

  const snaps = data.snapshots;
  return (
    <div className="stack">
      <div className="filters">
        <h2>Evolução</h2>
        <select value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="Período">
          <option value={30}>30 dias</option><option value={90}>90 dias</option><option value={180}>180 dias</option><option value={365}>1 ano</option>
        </select>
      </div>
      <p className="notice">O histórico é construído a partir de snapshots diários salvos pelo Dev Dash. {data.first_snapshot
        ? `O primeiro snapshot deste perfil é de ${formatDay(data.first_snapshot)}; não há dados anteriores a isso.`
        : "Ainda não há snapshots deste perfil."}</p>
      {snaps.length < 2 ? (
        <StateMessage title="Histórico ainda curto">São necessários pelo menos dois dias de snapshots para desenhar a evolução. Volte amanhã.</StateMessage>
      ) : (
        <div className="grid-2">
          <Series data={snaps} keyName="total_stars" color="#fbbf24" title="Estrelas (repositórios próprios)" />
          <Series data={snaps} keyName="followers" color="#4f8cff" title="Seguidores" />
          <Series data={snaps} keyName="public_repos" color="#55d6e8" title="Repositórios públicos" />
        </div>
      )}
      <section className="glass card">
        <h2>Marcos</h2>
        {data.milestones.length === 0 ? <p className="muted">Nenhum marco no período.</p> : (
          <ul className="timeline">{data.milestones.map((m, i) => <li key={i}><time>{formatDay(m.date)}</time> {m.label}</li>)}</ul>
        )}
      </section>
    </div>
  );
}
