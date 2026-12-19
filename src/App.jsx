import { useEffect, useRef, useState } from "react";
import Header from "./components/Header";
import Sidebar from "./components/Sidebar";
import LoadingSkeleton from "./components/LoadingSkeleton";
import Dashboard from "./pages/Dashboard";
import Repositories from "./pages/Repositories";
import Analytics from "./pages/Analytics";
import Favorites from "./pages/Favorites";
import useGithubUser from "./hooks/useGithubUser";
import useFavorites from "./hooks/useFavorites";
import AIOpinion from "./pages/AIOpinion";
import Profile from "./pages/Profile";
import useAuth from "./hooks/useAuth";
import useSearchHistory from "./hooks/useSearchHistory";
import useProfile from "./hooks/useProfile";
import AuthModal from "./components/AuthModal";

const ERRORS = {
  USER_NOT_FOUND: [
    "Usuário não encontrado",
    "Verifique o nome e tente novamente.",
  ],
  RATE_LIMIT: [
    "Limite da API atingido",
    "O GitHub permite 60 requisições por hora sem token. Tente de novo mais tarde.",
  ],
};

export default function App() {
  const [username, setUsername] = useState("G-Leao");
  const [page, setPage] = useState("overview");
  const auth = useAuth();
  const userId = auth.user?.id ?? null;
  const { user, repos, events, loading, error } = useGithubUser(username);
  const { favorites, isFavorite, toggle } = useFavorites(userId);
  const profile = useProfile(userId);
  const { items: historyItems, add: addHistory, clear: clearHistory } = useSearchHistory(userId);
  const [showAuth, setShowAuth] = useState(false);
  const searched = useRef(null);

  const search = (name) => {
    if (name.toLowerCase() === username.toLowerCase()) {
      if (user && !loading) addHistory(user.login);
    } else {
      searched.current = name;
    }
    setUsername(name);
    setPage("overview");
  };

  // Só entra no histórico a busca que realmente encontrou o perfil.
  useEffect(() => {
    const wanted = searched.current;
    if (!wanted || loading || !user) return;
    if (user.login.toLowerCase() !== wanted.toLowerCase()) return;
    searched.current = null;
    addHistory(user.login);
  }, [user, loading, addHistory]);

  const logout = () => {
    if (page === "profile") setPage("overview");
    auth.signOut();
  };

  function content() {
    if (page === "favorites")
      return (
        <Favorites
          favorites={favorites}
          onToggle={toggle}
          guestHint={auth.enabled && !auth.loading && !auth.user}
        />
      );

    if (page === "profile" && auth.user)
      return (
        <Profile
          user={auth.user}
          profile={profile}
          favoritesCount={favorites.length}
          historyItems={historyItems}
          onClearHistory={clearHistory}
          onSearch={search}
        />
      );

    if (loading) return <LoadingSkeleton />;

    if (error) {
      const [title, text] = ERRORS[error] || [
        "Não foi possível carregar",
        "Confira sua conexão e tente novamente.",
      ];

      return (
        <div className="glass card empty">
          <h2>:( {title}</h2>
          <p className="muted">{text}</p>

          <button
            className="btn"
            onClick={() => document.getElementById("search")?.focus()}
          >
            Nova busca
          </button>
        </div>
      );
    }

    if (page === "repos")
      return (
        <Repositories repos={repos} isFavorite={isFavorite} onToggle={toggle} />
      );

    if (page === "analytics")
      return <Analytics repos={repos} events={events} />;

    if (page === "ai")
      return (
        <AIOpinion key={user.login} user={user} repos={repos} events={events} />
      );

    return <Dashboard user={user} repos={repos} />;
  }

  return (
    <div className="app">
      <Sidebar page={page} onChange={setPage} />
      <main className="main">
        <Header
          onSearch={search}
          user={auth.user}
          displayName={profile.displayName}
          onLogin={auth.enabled && !auth.loading ? () => setShowAuth(true) : undefined}
          onProfile={() => setPage("profile")}
          onLogout={logout}
        />
        <div className="content">{content()}</div>
      </main>
      {(showAuth || auth.recovery) && (
        <AuthModal
          recovery={auth.recovery}
          onClose={auth.recovery ? auth.dismissRecovery : () => setShowAuth(false)}
          onSignIn={auth.signIn}
          onSignUp={auth.signUp}
          onOAuth={auth.signInWithProvider}
          onReset={auth.resetPassword}
          onUpdatePassword={auth.updatePassword}
        />
      )}
    </div>
  );
}
