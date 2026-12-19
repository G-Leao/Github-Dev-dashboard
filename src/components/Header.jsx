import SearchBar from "./SearchBar";

export default function Header({ onSearch, user, displayName, onLogin, onProfile, onLogout }) {
  return (
    <header className="header glass">
      <div className="header-title">
        <p className="eyebrow">Developer workspace</p>
        <h1>GitHub Dev Dashboard</h1>
      </div>
      <SearchBar onSearch={onSearch} />
      {onLogin &&
        (user ? (
          <div className="account">
            <button
              className="btn ghost account-name"
              onClick={onProfile}
              title="Meu perfil"
            >
              {displayName || user.email}
            </button>
            <button className="btn ghost" onClick={onLogout}>
              Sair
            </button>
          </div>
        ) : (
          <button className="btn ghost" onClick={onLogin}>
            Entrar
          </button>
        ))}
    </header>
  );
}
