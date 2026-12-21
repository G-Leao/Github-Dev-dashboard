import { useOutletContext } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Heatmap from "../components/Heatmap";
import LoadingSkeleton from "../components/LoadingSkeleton";
import { ErrorState } from "../components/StateMessage";
import { axis, tooltipStyle } from "../components/ChartTheme";
import useApi from "../hooks/useApi";
import { api } from "../services/api";
import { formatDay } from "../utils/formatters";

const WEEKDAYS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"];

export default function Analytics() {
  const { login } = useOutletContext();
  const { data, error, loading, reload } = useApi((s) => api.activity(login, s), [login]);
  if (loading) return <LoadingSkeleton />;
  if (error) return <ErrorState error={error} onRetry={reload} />;

  const w = data.window;
  const commits = data.commits_by_repo.slice(0, 8).map((c) => ({ name: c.repo.split("/").pop(), commits: c.commits }));
  const weekday = data.distributions.weekday.map((n, i) => ({ name: WEEKDAYS[i], eventos: n }));
  const period = w.first ? `${formatDay(w.first)} a ${formatDay(w.last)} (${w.days} dias, ${w.events} eventos públicos)` : "sem eventos";

  return (
    <div className="stack">
      <section className="glass card">
        <h2>Commits por projeto</h2>
        <p className="muted small">Janela real dos eventos públicos retornados pelo GitHub: {period}. O GitHub limita esse histórico a cerca de 90 dias e 300 eventos.</p>
        {commits.length === 0 ? (
          <p className="chart-empty muted">Nenhum push registrado na janela de eventos disponível.</p>
        ) : (
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={commits} margin={{ top: 10, right: 14, bottom: 4, left: -8 }}>
                <defs><linearGradient id="commitBars" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#56d364" /><stop offset="100%" stopColor="#196c2e" /></linearGradient></defs>
                <CartesianGrid stroke="rgba(147,163,189,.12)" vertical={false} />
                <XAxis dataKey="name" {...axis} tick={{ fontSize: 11 }} axisLine={{ stroke: "rgba(147,163,189,.16)" }} angle={-20} textAnchor="end" height={60} />
                <YAxis allowDecimals={false} {...axis} axisLine={false} width={38} />
                <Tooltip {...tooltipStyle} cursor={{ fill: "rgba(63,185,80,.08)" }} formatter={(v) => [`${v} commits`, "Atividade"]} />
                <Bar dataKey="commits" fill="url(#commitBars)" radius={[7, 7, 0, 0]} maxBarSize={54} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
        {commits.length > 0 && (
          <details className="alt-table"><summary>Ver como tabela</summary>
            <table><thead><tr><th scope="col">Repositório</th><th scope="col">Commits</th></tr></thead>
              <tbody>{commits.map((c) => <tr key={c.name}><th scope="row">{c.name}</th><td>{c.commits}</td></tr>)}</tbody></table>
          </details>
        )}
      </section>

      <div className="grid-2">
        <section className="glass card">
          <h2>Consistência</h2>
          <ul className="kv">
            <li><span>Sequência atual</span><strong>{data.streaks.current} dia(s)</strong></li>
            <li><span>Maior sequência</span><strong>{data.streaks.longest} dia(s)</strong></li>
            <li><span>Semanas ativas (52)</span><strong>{data.consistency.active_weeks} ({Math.round(data.consistency.ratio * 100)}%)</strong></li>
            <li><span>Dias ativos por semana</span><strong>{data.consistency.avg_active_days_per_week}</strong></li>
          </ul>
          <p className="muted small">Base: {data.basis === "contributions" ? "calendário de contribuições do GitHub" : "eventos públicos recentes"}.</p>
        </section>
        <section className="glass card">
          <h2>Eventos por dia da semana</h2>
          <div className="chart small-chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weekday} margin={{ top: 10, right: 14, bottom: 4, left: -8 }}>
                <XAxis dataKey="name" {...axis} axisLine={false} />
                <YAxis allowDecimals={false} {...axis} axisLine={false} width={30} />
                <Tooltip {...tooltipStyle} formatter={(v) => [v, "eventos"]} />
                <Bar dataKey="eventos" fill="#55d6e8" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      <section className="glass card">
        <h2>Atividade recente</h2>
        <Heatmap grid={data.grid} unit="eventos" label="Eventos públicos nas últimas 8 semanas" />
        <p className="muted small">Cada célula conta eventos públicos de qualquer tipo, não apenas commits.</p>
      </section>

      {data.calendar && (
        <section className="glass card">
          <h2>Contribuições no último ano</h2>
          <Heatmap grid={data.calendar.grid} unit="contribuições" label="Calendário de contribuições" monthly={data.calendar.monthly} />
          <p className="muted small">Total no período: {data.calendar.total} contribuições.</p>
        </section>
      )}
    </div>
  );
}
