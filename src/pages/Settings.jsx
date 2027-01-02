import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { LoginNeeded } from "../components/AuthMenu";
import { useToast } from "../context/toast";
import { useAuth } from "../context/auth";
import { useFavorites } from "../context/favorites";
import useApi from "../hooks/useApi";
import { api } from "../services/api";
import { downloadFile, formatDateTime } from "../utils/formatters";
import { LEGAL_VERSION } from "../utils/legal";

const WIDGET_LABELS = { profile: "Cartão do perfil", stats: "Números principais", repos_by_year: "Repositórios por ano", languages: "Linguagens e stacks" };
const PROVIDERS = { email: "E-mail e senha", github: "GitHub" };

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
    setStatus(error ? { error: true, text: "Não foi possível salvar. Tente novamente." } : { text: "Perfil atualizado." });
  }

  return (
    <form className="profile-form" onSubmit={submit}>
      <label htmlFor="display-name" className="muted">Nome de exibição</label>
      <input id="display-name" maxLength={60} placeholder="Como você quer ser chamado" value={name} onChange={(e) => setName(e.target.value)} />
      <button className="btn" type="submit" disabled={busy}>{busy ? "Salvando..." : "Salvar"}</button>
      {status && <p className={status.error ? "auth-error" : "muted"}>{status.text}</p>}
    </form>
  );
}

function PasswordForm() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [status, setStatus] = useState(null);

  async function submit(event) {
    event.preventDefault();
    setStatus(null);
    try {
      await api.changePassword(current, next);
      setCurrent("");
      setNext("");
      setStatus({ text: "Senha alterada. As outras sessões foram encerradas." });
    } catch (e) {
      setStatus({ error: true, text: e.code === "INVALID_CREDENTIALS" ? "A senha atual está incorreta." : e.message });
    }
  }

  return (
    <form className="profile-form" onSubmit={submit}>
      <label htmlFor="pwd-current" className="muted">Alterar senha</label>
      <input id="pwd-current" type="password" required autoComplete="current-password" placeholder="Senha atual" value={current} onChange={(e) => setCurrent(e.target.value)} />
      <input type="password" required minLength={8} maxLength={128} autoComplete="new-password" placeholder="Nova senha (mín. 8 caracteres)" aria-label="Nova senha" value={next} onChange={(e) => setNext(e.target.value)} />
      <button className="btn" type="submit">Alterar senha</button>
      {status && <p className={status.error ? "auth-error" : "muted"}>{status.text}</p>}
    </form>
  );
}

export default function Settings() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <LoginNeeded>Perfil, preferências, histórico e privacidade ficam na sua conta.</LoginNeeded>;
  return <Account />;
}

function Account() {
  const { user, saveName, setPreferences, logout, acceptLegal } = useAuth();
  const { favorites } = useFavorites();
  const navigate = useNavigate();
  const toast = useToast();
  const prefs = useApi(() => api.preferences(), []);
  const searches = useApi(() => api.searches(), []);
  const [confirm, setConfirm] = useState("");
  const [deletePassword, setDeletePassword] = useState("");
  const [deleteError, setDeleteError] = useState(null);
  const [legalChecked, setLegalChecked] = useState(false);
  const [legalBusy, setLegalBusy] = useState(false);

  const current = user.preferences || {};
  const all = prefs.data?.available_widgets || Object.keys(WIDGET_LABELS);
  const widgets = current.widgets || all;
  const providers = (user.providers || []).map((p) => PROVIDERS[p] || p).join(", ");

  async function save(patch) {
    try {
      const r = await api.savePreferences(patch);
      setPreferences(r.preferences);
      toast("Preferências salvas.", "success");
    } catch (e) {
      toast(e.message, "error");
    }
  }
  const toggleWidget = (w) => save({ widgets: widgets.includes(w) ? widgets.filter((x) => x !== w) : all.filter((x) => widgets.includes(x) || x === w) });

  async function exportAll() {
    const d = await api.exportData();
    downloadFile("devdash-meus-dados.json", JSON.stringify(d, null, 2), "application/json");
  }
  async function remove() {
    setDeleteError(null);
    try {
      await api.deleteAccount(deletePassword);
    } catch (e) {
      setDeleteError(e.code === "INVALID_CREDENTIALS" ? "A senha atual está incorreta." : e.message);
      return;
    }
    await logout();
    toast("Sua conta foi excluída. Dados públicos em cache e snapshots seguem a retenção descrita em Privacidade.", "success");
  }

  const legalCurrent = user.legal_version === LEGAL_VERSION;

  async function registerLegalAcceptance() {
    setLegalBusy(true);
    const { error } = await acceptLegal();
    setLegalBusy(false);
    toast(error ? "Não foi possível registrar o aceite. Tente novamente." : "Aceite registrado. Obrigado.", error ? "error" : "success");
  }

  return (
    <div className="stack">
      <h2>Meu perfil</h2>
      <section className="glass card profile-card">
        {user.email && <p><span className="muted">E-mail:</span> {user.email}</p>}
        {providers && <p><span className="muted">Entrou com:</span> {providers}</p>}
        {user.created_at && <p><span className="muted">Conta criada em:</span> {new Date(user.created_at).toLocaleDateString("pt-BR")}</p>}
        <p><span className="muted">Favoritos salvos:</span> {favorites.length}</p>
        <NameForm initial={user.name || ""} onSave={saveName} />
        {user.providers?.includes("email") && <PasswordForm />}
      </section>

      <section className="glass card profile-card">
        <h3>Visão geral</h3>
        <p className="muted small">Quais blocos aparecem no Overview.</p>
        {all.map((w) => (
          <label key={w} className="check"><input type="checkbox" checked={widgets.includes(w)} onChange={() => toggleWidget(w)} /> {WIDGET_LABELS[w] || w}</label>
        ))}
        <label className="check"><input type="checkbox" checked={!!current.include_forks} onChange={(e) => save({ include_forks: e.target.checked })} /> Contar forks nos números do Overview</label>
      </section>

      <section className="glass card profile-card">
        <h3>Histórico de pesquisas</h3>
        {searches.data?.items.length ? (
          <div className="history-list">
            {searches.data.items.map((s) => (
              <button key={s.login} className="btn ghost" title={formatDateTime(s.searched_at)} onClick={() => navigate(`/u/${s.login}`)}>{s.login}</button>
            ))}
          </div>
        ) : <p className="muted">Os perfis que você pesquisar aparecerão aqui.</p>}
        {searches.data?.items.length > 0 && <button className="btn ghost" onClick={async () => { await api.clearSearches(); searches.reload(); }}>Limpar histórico</button>}
      </section>

      <section className="glass card profile-card">
        <h3>Privacidade</h3>
        <p className="muted small">
          Na sua conta ficam e-mail, nome de exibição, senha somente como hash Argon2 ou dados básicos do login com
          GitHub, favoritos e notas, histórico de buscas, lista de acompanhamento, metas, preferências, sessões,
          uso diário de IA e análises de IA com pergunta e resultado. O token OAuth do GitHub não é armazenado.
          Dados públicos do GitHub também ficam em cache e snapshots para histórico e evolução.
        </p>
        <p className="legal-links">
          <Link to="/privacidade">Política de Privacidade</Link>
          <Link to="/termos">Termos de Uso</Link>
        </p>
        {legalCurrent ? (
          <p className="muted small">
            Aceite registrado para a versão {user.legal_version}
            {user.legal_accepted_at ? ` em ${formatDateTime(user.legal_accepted_at)}` : ""}.
          </p>
        ) : (
          <>
            <p className="muted small">
              {user.legal_version
                ? `Seu aceite registrado é da versão ${user.legal_version}. A versão vigente é ${LEGAL_VERSION}.`
                : `Ainda não há aceite registrado nesta conta. A versão vigente é ${LEGAL_VERSION}.`}
            </p>
            <label className="check auth-legal-check">
              <input type="checkbox" checked={legalChecked} onChange={(e) => setLegalChecked(e.target.checked)} />
              <span>
                Li e aceito a <Link to="/privacidade">Política de Privacidade</Link> e os{" "}
                <Link to="/termos">Termos de Uso</Link> vigentes.
              </span>
            </label>
            <button className="btn ghost" disabled={!legalChecked || legalBusy} onClick={registerLegalAcceptance}>
              {legalBusy ? "Registrando..." : "Registrar aceite"}
            </button>
          </>
        )}
        <button className="btn ghost" onClick={exportAll}>Exportar meus dados</button>
        <p className="muted small">
          Excluir a conta remove os dados ligados ao seu usuário, incluindo sessões, favoritos, buscas,
          acompanhamento, metas, preferências e as análises de IA da conta, com pergunta e resultado. Dados
          públicos de perfil em cache e snapshots seguem a retenção própria. Os detalhes estão na Política de
          Privacidade. Digite <strong>EXCLUIR</strong> para confirmar
          {user.providers?.includes("email") ? " e informe a senha atual" : ""}.
        </p>
        <div className="filters">
          <input value={confirm} onChange={(e) => setConfirm(e.target.value)} aria-label="Confirmação" />
          {user.providers?.includes("email") && (
            <input
              type="password"
              value={deletePassword}
              onChange={(e) => setDeletePassword(e.target.value)}
              autoComplete="current-password"
              placeholder="Senha atual"
              aria-label="Senha atual para excluir a conta"
            />
          )}
          <button
            className="btn danger"
            disabled={confirm !== "EXCLUIR" || (user.providers?.includes("email") && !deletePassword)}
            onClick={remove}
          >
            Excluir meus dados
          </button>
        </div>
        {deleteError && <p className="auth-error" role="alert">{deleteError}</p>}
      </section>
    </div>
  );
}
