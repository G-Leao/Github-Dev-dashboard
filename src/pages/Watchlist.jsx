import { useState } from "react";
import { Link } from "react-router-dom";
import { LoginNeeded } from "../components/AuthMenu";
import { ErrorState } from "../components/StateMessage";
import { useToast } from "../context/toast";
import { useAuth } from "../context/auth";
import useApi from "../hooks/useApi";
import { api } from "../services/api";
import { signed } from "../utils/formatters";

export default function Watchlist() {
  const { user } = useAuth();
  if (!user) return <LoginNeeded>A lista de acompanhamento fica salva na sua conta.</LoginNeeded>;
  return <List />;
}

function List() {
  const { data, error, reload } = useApi(() => api.watchlist(), []);
  const [login, setLogin] = useState("");
  const toast = useToast();

  async function add(e) {
    e.preventDefault();
    const v = login.trim().replace(/^@/, "");
    if (!v) return;
    try {
      await api.watch(v);
      setLogin("");
      reload();
    } catch (err) {
      toast(err.message, "error");
    }
  }
  async function remove(l) {
    await api.unwatch(l).catch((err) => toast(err.message, "error"));
    reload();
  }
  async function seen(l) {
    await api.seen(l).catch(() => {});
    reload();
  }

  return (
    <div className="stack">
      <h2>Perfis acompanhados</h2>
      <form className="filters" onSubmit={add}>
        <input value={login} onChange={(e) => setLogin(e.target.value)} placeholder="login do GitHub" aria-label="Login do GitHub" maxLength={39} />
        <button className="btn" type="submit">Acompanhar</button>
      </form>
      {error && <ErrorState error={error} onRetry={reload} />}
      {data?.items.length === 0 && <p className="muted glass card">Nenhum perfil acompanhado. Os snapshots diários permitem ver mudanças desde a última vez que você olhou.</p>}
      <div className="grid-cards">
        {data?.items.map((p) => (
          <article key={p.login} className="repo glass">
            <div className="repo-top"><h3><Link to={`/u/${p.login}`}>@{p.login}</Link></h3></div>
            <p className="muted">{p.followers} seguidores · {p.public_repos} repositórios</p>
            {p.changes ? (
              <p className="small">Desde {p.changes.since}: estrelas {signed(p.changes.stars)}, seguidores {signed(p.changes.followers)}, repositórios {signed(p.changes.repos)}</p>
            ) : <p className="muted small">Sem histórico suficiente ainda.</p>}
            <div className="row-actions">
              <button className="btn ghost" onClick={() => seen(p.login)}>Marcar como visto</button>
              <button className="btn ghost" onClick={() => remove(p.login)}>Remover</button>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
