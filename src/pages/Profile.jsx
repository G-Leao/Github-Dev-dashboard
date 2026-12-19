import { useState } from "react";

const PROVIDERS = { email: "E-mail e senha", google: "Google", github: "GitHub" };

function NameForm({ initial, onSave }) {
  const [name, setName] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState(null);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setStatus(null);
    const { error } = await onSave(name);
    setBusy(false);
    setStatus(
      error
        ? { error: true, text: "Não foi possível salvar. Tente novamente." }
        : { text: "Perfil atualizado." },
    );
  }

  return (
    <form className="profile-form" onSubmit={submit}>
      <label htmlFor="display-name" className="muted">
        Nome de exibição
      </label>
      <input
        id="display-name"
        maxLength={40}
        placeholder="Como você quer ser chamado"
        value={name}
        onChange={(e) => setName(e.target.value)}
      />
      <button className="btn" type="submit" disabled={busy}>
        {busy ? "Salvando..." : "Salvar"}
      </button>
      {status && <p className={status.error ? "auth-error" : "muted"}>{status.text}</p>}
    </form>
  );
}

export default function Profile({
  user,
  profile,
  favoritesCount,
  historyItems,
  onClearHistory,
  onSearch,
}) {
  const providers = (user.app_metadata?.providers || [])
    .map((p) => PROVIDERS[p] || p)
    .join(", ");
  const since = new Date(user.created_at).toLocaleDateString("pt-BR");

  return (
    <div className="stack">
      <h2>Meu perfil</h2>

      <section className="glass card profile-card">
        <p>
          <span className="muted">E-mail:</span> {user.email}
        </p>
        <p>
          <span className="muted">Entrou com:</span> {providers || "—"}
        </p>
        <p>
          <span className="muted">Conta criada em:</span> {since}
        </p>
        <p>
          <span className="muted">Favoritos salvos:</span> {favoritesCount}
        </p>
        {profile.loading ? (
          <p className="muted">Carregando perfil...</p>
        ) : (
          <NameForm initial={profile.displayName} onSave={profile.save} />
        )}
      </section>

      <section className="glass card profile-card">
        <h2>Histórico de pesquisas</h2>
        {historyItems.length === 0 ? (
          <p className="muted">Os perfis que você pesquisar aparecerão aqui.</p>
        ) : (
          <>
            <div className="history-list">
              {historyItems.map((item) => (
                <button
                  key={item.id}
                  className="btn ghost"
                  onClick={() => onSearch(item.username)}
                >
                  {item.username}
                </button>
              ))}
            </div>
            <button className="btn ghost" onClick={onClearHistory}>
              Limpar histórico
            </button>
          </>
        )}
      </section>
    </div>
  );
}
