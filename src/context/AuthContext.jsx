import { useCallback, useEffect, useMemo, useState } from "react";
import { AuthContext } from "./auth";
import { api } from "../services/api";
import AuthModal from "../components/AuthModal";
import { LEGAL_VERSION } from "../utils/legal";

/** Contas do próprio backend: sessão em cookie HttpOnly. O front só pergunta "quem sou eu?" e envia o formulário. */
export function AuthProvider({ children }) {
  const [state, setState] = useState({ user: null, loading: true });
  const [config, setConfig] = useState({ github: false, dev_login: false });
  const [showAuth, setShowAuth] = useState(false);

  useEffect(() => {
    let alive = true;
    Promise.all([api.me().catch(() => ({ user: null })), api.config().catch(() => ({}))]).then(([me, cfg]) => {
      if (!alive) return;
      setState({ user: me.user, loading: false });
      setConfig((c) => ({ ...c, ...cfg }));
    });
    return () => {
      alive = false;
    };
  }, []);

  const setUser = useCallback((user) => setState({ user, loading: false }), []);
  const signIn = useCallback(async (email, password) => {
    try {
      setUser((await api.login(email, password)).user);
      return {};
    } catch (error) {
      return { error };
    }
  }, [setUser]);
  const signUp = useCallback(async (email, password, acceptLegal) => {
    try {
      const acceptance = { accept_legal: Boolean(acceptLegal), legal_version: LEGAL_VERSION };
      setUser((await api.register(email, password, acceptance)).user);
      return {};
    } catch (error) {
      return { error };
    }
  }, [setUser]);
  const acceptLegal = useCallback(async () => {
    try {
      setUser((await api.acceptLegal({ accept_legal: true, legal_version: LEGAL_VERSION })).user);
      return {};
    } catch (error) {
      return { error };
    }
  }, [setUser]);
  const devLogin = useCallback(async (login) => setUser((await api.devLogin(login)).user), [setUser]);
  const logout = useCallback(async () => {
    await api.logout().catch(() => {});
    setUser(null);
  }, [setUser]);
  const saveName = useCallback(
    async (name) => {
      try {
        setUser((await api.updateProfile(name)).user);
        return {};
      } catch (error) {
        return { error };
      }
    },
    [setUser],
  );
  const setPreferences = useCallback(
    (preferences) => setState((s) => (s.user ? { ...s, user: { ...s.user, preferences } } : s)),
    [],
  );
  const openLogin = useCallback(() => setShowAuth(true), []);

  const value = useMemo(
    () => ({
      user: state.user,
      loading: state.loading,
      config,
      displayName: state.user?.name || state.user?.login || state.user?.email || "",
      openLogin, logout, devLogin, signIn, signUp, saveName, setPreferences, acceptLegal,
    }),
    [state, config, openLogin, logout, devLogin, signIn, signUp, saveName, setPreferences, acceptLegal],
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
      {showAuth && !state.user && (
        <AuthModal githubEnabled={config.github} onClose={() => setShowAuth(false)} onSignIn={signIn} onSignUp={signUp} />
      )}
    </AuthContext.Provider>
  );
}
