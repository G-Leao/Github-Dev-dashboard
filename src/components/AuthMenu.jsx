import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/auth";

export default function AuthMenu() {
  const { user, loading, config, displayName, devLogin, logout, openLogin } = useAuth();
  const [dev, setDev] = useState("");
  if (loading) return null;

  if (user)
    return (
      <div className="account">
        <Link to="/settings" className="btn ghost account-name" title="Meu perfil">{displayName}</Link>
        <button className="btn ghost" onClick={logout}>Sair</button>
      </div>
    );

  if (!config.dev_login)
    return <button className="btn ghost" onClick={openLogin}>Entrar</button>;

  if (config.dev_login)
    return (
      <form className="account" onSubmit={(e) => { e.preventDefault(); dev.trim() && devLogin(dev.trim()); }}>
        <button className="btn ghost" type="button" onClick={openLogin}>Entrar</button>
        <input value={dev} onChange={(e) => setDev(e.target.value)} placeholder="login de teste" aria-label="Login de desenvolvimento" maxLength={39} />
        <button className="btn ghost" type="submit">Entrar (dev)</button>
      </form>
    );
  return null;
}

export function LoginNeeded({ children }) {
  const { openLogin } = useAuth();
  return (
    <div className="glass card empty">
      <h2>Entre para continuar</h2>
      <p className="muted">{children}</p>
      <button className="btn" onClick={openLogin}>Entrar ou criar conta</button>
    </div>
  );
}
