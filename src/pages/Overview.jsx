import { useOutletContext } from "react-router-dom";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import ProfileCard from "../components/ProfileCard";
import StatCard from "../components/StatCard";
import LanguageChart from "../components/LanguageChart";
import Icon from "../components/Icon";
import LoadingSkeleton from "../components/LoadingSkeleton";
import { ErrorState } from "../components/StateMessage";
import { axis, tooltipStyle } from "../components/ChartTheme";
import useApi from "../hooks/useApi";
import { api } from "../services/api";
import { useAuth } from "../context/auth";
import { formatNumber } from "../utils/formatters";

const BASIS = {
  bytes: "Proporção por bytes de código (linguagens de cada repositório).",
  repos: "Proporção por número de repositórios (a linguagem principal de cada um).",
};

export default function Overview() {
  const { login } = useOutletContext();
  const { user } = useAuth();
  const prefs = user?.preferences || {};
  const includeForks = prefs.include_forks ?? false;
  const { data, error, loading, reload } = useApi((s) => api.overview(login, includeForks, s), [login, includeForks]);
  const stack = useApi((s) => api.stack(login, s), [login]);

  if (loading) return <LoadingSkeleton />;
  if (error) return <ErrorState error={error} onRetry={reload} />;

  const widgets = prefs.widgets || ["profile", "stats", "repos_by_year", "languages"];
  const show = (w) => widgets.includes(w);
  const t = data.totals;

  return (
    <div className="stack">
      {data.meta.stale && <p className="notice">Exibindo dados salvos: o GitHub não respondeu na última atualização.</p>}
      {show("profile") && <ProfileCard user={data.profile} />}
      {show("stats") && (
        <div className="grid-3">
          <StatCard icon={<Icon name="repos" size={22} />} value={formatNumber(t.public_repos)} label="Repositórios"
            detail={t.truncated ? `${formatNumber(t.repos_loaded)} carregados` : "públicos"} />
          <StatCard icon={<Icon name="followers" size={22} />} value={formatNumber(t.followers)} label="Seguidores" />
          <StatCard icon={<Icon name="star" size={22} />} value={formatNumber(t.stars)} label="Estrelas recebidas"
            detail={includeForks ? "inclui forks" : `${t.forks_excluded} fork(s) fora da conta`} />
        </div>
      )}
      <div className="grid-2">
        {show("repos_by_year") && (
          <section className="glass card">
            <h2>Repositórios criados por ano</h2>
            <div className="chart">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.repos_by_year} margin={{ top: 10, right: 14, bottom: 4, left: -8 }}>
                  <defs><linearGradient id="reposLine" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stopColor="#2f7dff" /><stop offset="100%" stopColor="#4de4ef" /></linearGradient></defs>
                  <CartesianGrid stroke="rgba(147,163,189,.12)" vertical={false} />
                  <XAxis dataKey="year" {...axis} axisLine={{ stroke: "rgba(147,163,189,.16)" }} />
                  <YAxis allowDecimals={false} {...axis} axisLine={false} width={38} />
                  <Tooltip {...tooltipStyle} formatter={(v) => [v, "repositórios"]} />
                  <Line type="monotone" dataKey="repos" stroke="url(#reposLine)" strokeWidth={3} dot={{ r: 3.5, fill: "#08111f", stroke: "#4de4ef", strokeWidth: 2 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>
        )}
        {show("languages") && (
          <section className="glass card">
            <h2>Linguagens e stacks</h2>
            <LanguageChart data={data.languages.items} />
            <p className="muted small">{BASIS[data.languages.basis]}</p>
            {stack.data && (stack.data.frameworks.length > 0 || stack.data.tools.length > 0) && (
              <p className="chips">
                {[...stack.data.frameworks, ...stack.data.tools].slice(0, 12).map((x) => <span key={x.name} className="chip">{x.name}</span>)}
              </p>
            )}
            {stack.data && <p className="muted small">{stack.data.note} ({stack.data.analyzed_repos} de {stack.data.total_repos} analisados)</p>}
          </section>
        )}
      </div>
    </div>
  );
}
