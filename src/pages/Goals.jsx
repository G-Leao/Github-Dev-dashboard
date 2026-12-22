import { useState } from "react";
import { Link } from "react-router-dom";
import { LoginNeeded } from "../components/AuthMenu";
import { ErrorState } from "../components/StateMessage";
import { useToast } from "../context/toast";
import { useAuth } from "../context/auth";
import useApi from "../hooks/useApi";
import { api } from "../services/api";
import { describeNeed, groupAchievements, levelPct, periodName, statusOf } from "../utils/goals";

const lastLogin = () => {
  try {
    return localStorage.getItem("devdash:last-login") || "";
  } catch {
    return "";
  }
};

export default function Goals() {
  const { user } = useAuth();
  if (!user) return <LoginNeeded>As metas, o XP e as conquistas ficam salvos na sua conta.</LoginNeeded>;
  return <GoalsBoard user={user} />;
}

function GoalsBoard({ user }) {
  const { data, error, reload } = useApi(() => api.goals(), []);
  const toast = useToast();

  async function remove(goal) {
    try {
      await api.deleteGoal(goal.id);
      reload();
    } catch (err) {
      toast(err.message, "error");
    }
  }

  return (
    <div className="stack">
      <h2>Metas</h2>
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && (
        <>
          <LevelCard summary={data.summary} />
          <NewGoal
            catalog={data.catalog}
            full={data.goals.length >= data.limit}
            defaultLogin={user.preferences?.default_login || lastLogin()}
            onCreated={reload}
          />
          {data.goals.length === 0 ? (
            <p className="muted glass card">
              Nenhuma meta ainda. Defina algo mensurável, como “20 commits por semana”, e o painel acompanha sozinho.
            </p>
          ) : (
            <div className="grid-cards">
              {data.goals.map((g) => (
                <GoalCard key={g.id} goal={g} onRemove={() => remove(g)} onChanged={reload} />
              ))}
            </div>
          )}
          <Achievements list={data.achievements} />
          <p className="muted small">
            O progresso é recalculado a partir dos dados salvos do GitHub, sem contagem manual. O histórico de cada meta
            começa no período em que ela foi criada. Eventos públicos cobrem cerca de 90 dias; o calendário de
            contribuições exige um token configurado no servidor.
          </p>
        </>
      )}
    </div>
  );
}

function LevelCard({ summary }) {
  const pct = levelPct(summary);
  return (
    <section className="glass card level-card" aria-label="Nível">
      <div className="score-ring" aria-hidden="true">
        <strong>{summary.level}</strong>
        <span>nível</span>
      </div>
      <div className="level-body">
        <p>
          <strong>{summary.xp} XP</strong>
          <span className="muted"> · faltam {summary.next_level_at - summary.xp} para o nível {summary.level + 1}</span>
        </p>
        <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Progresso do nível">
          <span style={{ width: `${pct}%` }} />
        </div>
        <p className="muted small">
          {summary.goal_xp} XP de metas · {summary.achievement_xp} XP de conquistas
          {summary.stale && " · dados do GitHub podem estar desatualizados"}
        </p>
      </div>
    </section>
  );
}

function NewGoal({ catalog, full, defaultLogin, onCreated }) {
  const [login, setLogin] = useState(defaultLogin);
  const [metric, setMetric] = useState(catalog[0].metric);
  const spec = catalog.find((c) => c.metric === metric);
  const periodic = !spec.periods.includes(null);
  const [period, setPeriod] = useState("week");
  const [target, setTarget] = useState("20");
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    try {
      await api.createGoal({
        login: login.trim().replace(/^@/, ""),
        metric,
        period: periodic ? period : null,
        target: Number(target),
        title: title.trim() || null,
      });
      setTitle("");
      toast("Meta criada.", "success");
      onCreated();
    } catch (err) {
      toast(err.message, "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="glass card goal-form" onSubmit={submit} aria-label="Nova meta">
      <h3>Nova meta</h3>
      <div className="filters">
        <label>
          <span className="small muted">Perfil</span>
          <input value={login} onChange={(e) => setLogin(e.target.value)} placeholder="login do GitHub" maxLength={39} required />
        </label>
        <label>
          <span className="small muted">Tipo</span>
          <select value={metric} onChange={(e) => setMetric(e.target.value)}>
            {catalog.map((c) => (
              <option key={c.metric} value={c.metric}>{c.label}</option>
            ))}
          </select>
        </label>
        {periodic && (
          <label>
            <span className="small muted">Período</span>
            <select value={period} onChange={(e) => setPeriod(e.target.value)}>
              {spec.periods.filter(Boolean).map((p) => (
                <option key={p} value={p}>por {periodName(p)}</option>
              ))}
            </select>
          </label>
        )}
        <label>
          <span className="small muted">Alvo ({spec.unit})</span>
          <input type="number" min={1} value={target} onChange={(e) => setTarget(e.target.value)} required />
        </label>
        <label>
          <span className="small muted">Nome (opcional)</span>
          <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={80} placeholder="ex.: Ritmo de estudo" />
        </label>
        <button className="btn" type="submit" disabled={busy || full}>Criar meta</button>
      </div>
      <p className="muted small">{full ? "Limite de metas atingido. Remova alguma para criar outra." : spec.hint}</p>
    </form>
  );
}

function GoalCard({ goal, onRemove, onChanged }) {
  const { progress } = goal;
  const st = statusOf(progress);
  const [editing, setEditing] = useState(false);
  const [target, setTarget] = useState(String(goal.target));
  const toast = useToast();

  async function save(e) {
    e.preventDefault();
    try {
      await api.updateGoal(goal.id, { target: Number(target) });
      setEditing(false);
      onChanged();
    } catch (err) {
      toast(err.message, "error");
    }
  }

  return (
    <article className="repo glass goal">
      <div className="repo-top">
        <h3>{goal.title}</h3>
        <span className={`chip tone-${st.tone}`}>{st.label}</span>
      </div>
      <p className="muted small">
        <Link to={`/u/${goal.login}`}>@{goal.login}</Link> · {goal.label}
        {goal.period && ` · ${progress.period.start.slice(8)}/${progress.period.start.slice(5, 7)} a ${progress.period.end.slice(8)}/${progress.period.end.slice(5, 7)}`}
      </p>
      <p className="goal-count">
        <strong>{progress.current}</strong> <span className="muted">de {progress.target} {goal.unit}</span>
      </p>
      <div className={`bar tone-${st.tone}`} role="progressbar" aria-valuenow={progress.pct} aria-valuemin={0} aria-valuemax={100} aria-label={goal.title}>
        <span style={{ width: `${progress.pct}%` }} />
      </div>
      <p className="small">{describeNeed(goal)}</p>
      {goal.period && (
        <div className="goal-history">
          <ul className="goal-dots" aria-label="Períodos anteriores">
            {progress.history.map((h) => (
              <li key={h.start} className={h.hit ? "hit" : "miss"} title={`${h.start}: ${h.value} (${h.hit ? "bateu" : "não bateu"})`} />
            ))}
          </ul>
          <span className="muted small">
            {progress.period_streak > 0
              ? `${progress.period_streak} ${progress.period_streak === 1 ? "período seguido" : "períodos seguidos"}`
              : "sem sequência ativa"}
          </span>
        </div>
      )}
      {goal.basis === "events" && <p className="muted small">Base: eventos públicos (sem token no servidor).</p>}
      {editing ? (
        <form className="row-actions" onSubmit={save}>
          <input type="number" min={1} value={target} onChange={(e) => setTarget(e.target.value)} aria-label="Novo alvo" />
          <button className="btn" type="submit">Salvar</button>
          <button className="btn ghost" type="button" onClick={() => setEditing(false)}>Cancelar</button>
        </form>
      ) : (
        <div className="row-actions">
          <button className="btn ghost" onClick={() => setEditing(true)}>Alterar alvo</button>
          <button className="btn ghost" onClick={onRemove}>Remover</button>
        </div>
      )}
    </article>
  );
}

function Achievements({ list }) {
  const groups = groupAchievements(list);
  if (groups.length === 0) return null;
  return (
    <section className="stack">
      <h2>Conquistas</h2>
      {groups.map((g) => (
        <div key={g.login} className="glass card">
          <h3>@{g.login} <span className="muted small">· {g.earned} de {g.items.length}</span></h3>
          <ul className="achievements">
            {g.items.map((a) => (
              <li key={a.id} className={a.earned ? "earned" : "locked"}>
                <strong>{a.title}</strong>
                <span className="small muted">{a.description}</span>
                <span className="small">{a.earned ? `Conquistada · +${a.xp} XP` : `${a.current} de ${a.target}`}</span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}
