import { useState } from "react";

const MESSAGES = {
  invalid_credentials: "E-mail ou senha incorretos.",
  email_not_confirmed: "Confirme seu e-mail antes de entrar.",
  user_already_exists: "Este e-mail já tem cadastro.",
  weak_password: "Senha fraca. Use pelo menos 6 caracteres.",
  same_password: "A nova senha deve ser diferente da atual.",
  over_email_send_rate_limit: "Muitos e-mails enviados. Tente mais tarde.",
  over_request_rate_limit: "Muitas tentativas. Aguarde um pouco.",
};

const TITLES = {
  login: "Entrar",
  signup: "Criar conta",
  forgot: "Recuperar senha",
  recovery: "Definir nova senha",
};

const SUBMIT_LABELS = {
  login: "Entrar",
  signup: "Cadastrar",
  forgot: "Enviar link",
  recovery: "Salvar senha",
};

function friendlyError(error) {
  return MESSAGES[error.code] || "Não foi possível concluir. Tente novamente.";
}

export default function AuthModal({
  recovery,
  onClose,
  onSignIn,
  onSignUp,
  onOAuth,
  onReset,
  onUpdatePassword,
}) {
  const [formMode, setFormMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);

  // Vindo do link de recuperação, o modal só mostra a nova senha.
  const mode = recovery ? "recovery" : formMode;

  function changeMode(next) {
    setFormMode(next);
    setMessage(null);
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);

    let result;
    if (mode === "recovery") result = await onUpdatePassword(password);
    else if (mode === "forgot") result = await onReset(email.trim());
    else if (mode === "signup") result = await onSignUp(email.trim(), password);
    else result = await onSignIn(email.trim(), password);
    setBusy(false);

    const { data, error } = result;
    if (error) {
      setMessage({ error: true, text: friendlyError(error) });
    } else if (mode === "forgot") {
      setMessage({
        text: "Se o e-mail estiver cadastrado, enviamos um link para redefinir a senha.",
      });
    } else if (mode === "signup" && !data.session) {
      setMessage({ text: "Conta criada! Confirme o e-mail que enviamos para entrar." });
    } else if (mode !== "recovery") {
      onClose();
    }
  }

  async function oauth(provider) {
    setMessage(null);
    const { error } = await onOAuth(provider);
    if (error) setMessage({ error: true, text: friendlyError(error) });
  }

  const showEmail = mode !== "recovery";
  const showPassword = mode !== "forgot";
  const showProviders = mode === "login" || mode === "signup";

  return (
    <div className="modal-backdrop" onClick={recovery ? undefined : onClose}>
      <form
        className="glass card auth-modal"
        onSubmit={submit}
        onClick={(e) => e.stopPropagation()}
      >
        <h2>{TITLES[mode]}</h2>

        {showProviders && (
          <>
            <button className="btn ghost" type="button" onClick={() => oauth("google")}>
              Continuar com Google
            </button>
            <button className="btn ghost" type="button" onClick={() => oauth("github")}>
              Continuar com GitHub
            </button>
            <p className="muted auth-divider">ou use e-mail e senha</p>
          </>
        )}

        {showEmail && (
          <input
            type="email"
            required
            placeholder="E-mail"
            aria-label="E-mail"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        )}
        {showPassword && (
          <input
            type="password"
            required
            minLength={6}
            placeholder={mode === "recovery" ? "Nova senha" : "Senha"}
            aria-label={mode === "recovery" ? "Nova senha" : "Senha"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        )}

        {message && (
          <p className={message.error ? "auth-error" : "muted"}>{message.text}</p>
        )}

        <button className="btn" type="submit" disabled={busy}>
          {busy ? "Aguarde..." : SUBMIT_LABELS[mode]}
        </button>

        <div className="auth-links">
          {mode === "login" && (
            <>
              <button className="btn ghost" type="button" onClick={() => changeMode("signup")}>
                Criar uma conta
              </button>
              <button className="btn ghost" type="button" onClick={() => changeMode("forgot")}>
                Esqueci a senha
              </button>
            </>
          )}
          {mode === "signup" && (
            <button className="btn ghost" type="button" onClick={() => changeMode("login")}>
              Já tenho conta
            </button>
          )}
          {mode === "forgot" && (
            <button className="btn ghost" type="button" onClick={() => changeMode("login")}>
              Voltar
            </button>
          )}
          {mode === "recovery" && (
            <button className="btn ghost" type="button" onClick={onClose}>
              Agora não
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
