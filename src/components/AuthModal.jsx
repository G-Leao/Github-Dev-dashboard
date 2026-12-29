import { useState } from "react";

const MESSAGES = {
  INVALID_CREDENTIALS: "E-mail ou senha incorretos.",
  EMAIL_TAKEN: "Este e-mail já tem cadastro.",
  VALIDATION_ERROR: "Confira o e-mail e use uma senha com pelo menos 8 caracteres.",
  RATE_LIMITED: "Muitas tentativas. Aguarde um pouco.",
  LEGAL_ACCEPTANCE_REQUIRED: "Para criar a conta, aceite a Política de Privacidade e os Termos de Uso.",
  NETWORK: "Não foi possível falar com o servidor.",
};

const friendlyError = (error) => MESSAGES[error?.code] || "Não foi possível concluir. Tente novamente.";

export default function AuthModal({ githubEnabled, onClose, onSignIn, onSignUp }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);
  const [accepted, setAccepted] = useState(false);
  const signup = mode === "signup";

  async function submit(event) {
    event.preventDefault();
    setMessage(null);
    if (signup && !accepted) {
      setMessage("Para criar a conta, aceite a Política de Privacidade e os Termos de Uso.");
      return;
    }
    setBusy(true);
    const { error } = signup
      ? await onSignUp(email.trim(), password, accepted)
      : await onSignIn(email.trim(), password);
    setBusy(false);
    if (error) setMessage(friendlyError(error));
    else onClose();
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <form className="glass card auth-modal" onSubmit={submit} onClick={(e) => e.stopPropagation()}
        role="dialog" aria-modal="true" aria-labelledby="auth-title">
        <h2 id="auth-title">{signup ? "Criar conta" : "Entrar"}</h2>

        {githubEnabled && (
          <>
            <a className="btn ghost" href="/api/v1/auth/github">Continuar com GitHub</a>
            <p className="muted auth-divider">ou use e-mail e senha</p>
          </>
        )}

        <input type="email" required autoComplete="email" placeholder="E-mail" aria-label="E-mail"
          value={email} onChange={(e) => setEmail(e.target.value)} maxLength={254} />
        <input type="password" required minLength={signup ? 8 : 1} maxLength={128} placeholder="Senha" aria-label="Senha"
          autoComplete={signup ? "new-password" : "current-password"} value={password} onChange={(e) => setPassword(e.target.value)} />
        {signup && <p className="muted small">Mínimo de 8 caracteres.</p>}
        {signup ? (
          <label className="check auth-legal-check">
            <input type="checkbox" required checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
            <span>
              Li e aceito a{" "}
              <a href="/privacidade" target="_blank" rel="noreferrer">Política de Privacidade</a> e os{" "}
              <a href="/termos" target="_blank" rel="noreferrer">Termos de Uso</a>.
            </span>
          </label>
        ) : (
          <p className="muted small auth-legal-links">
            Ao entrar, você pode consultar a{" "}
            <a href="/privacidade" target="_blank" rel="noreferrer">Política de Privacidade</a> e os{" "}
            <a href="/termos" target="_blank" rel="noreferrer">Termos de Uso</a>.
          </p>
        )}

        {message && <p className="auth-error" role="alert">{message}</p>}

        <button className="btn" type="submit" disabled={busy}>{busy ? "Aguarde..." : signup ? "Cadastrar" : "Entrar"}</button>

        <div className="auth-links">
          <button className="btn ghost" type="button" onClick={() => { setMode(signup ? "login" : "signup"); setMessage(null); }}>
            {signup ? "Já tenho conta" : "Criar uma conta"}
          </button>
          <button className="btn ghost" type="button" onClick={onClose}>Cancelar</button>
        </div>
      </form>
    </div>
  );
}
