import { Suspense, lazy, useEffect } from "react";
import { BrowserRouter, Navigate, Outlet, Route, Routes, useNavigate, useParams } from "react-router-dom";
import Header from "./components/Header";
import Navbar from "./components/Navbar";
import LoadingSkeleton from "./components/LoadingSkeleton";
import ErrorBoundary from "./components/ErrorBoundary";
import { StateMessage } from "./components/StateMessage";
import { ToastProvider } from "./components/Toast";
import { AuthProvider } from "./context/AuthContext";
import { useAuth } from "./context/auth";
import { FavoritesProvider } from "./context/FavoritesContext";

const Overview = lazy(() => import("./pages/Overview"));
const Repositories = lazy(() => import("./pages/Repositories"));
const Analytics = lazy(() => import("./pages/Analytics"));
const Evolution = lazy(() => import("./pages/Evolution"));
const Review = lazy(() => import("./pages/Review"));
const AIOpinion = lazy(() => import("./pages/AIOpinion"));
const Reports = lazy(() => import("./pages/Reports"));
const RepoDetail = lazy(() => import("./pages/RepoDetail"));
const Goals = lazy(() => import("./pages/Goals"));
const Compare = lazy(() => import("./pages/Compare"));
const Favorites = lazy(() => import("./pages/Favorites"));
const Watchlist = lazy(() => import("./pages/Watchlist"));
const Settings = lazy(() => import("./pages/Settings"));
const Privacy = lazy(() => import("./pages/Legal").then((m) => ({ default: m.Privacy })));
const Terms = lazy(() => import("./pages/Legal").then((m) => ({ default: m.Terms })));

const DEFAULT_LOGIN = "G-Leao";
const LAST = "devdash:last-login";
const lastLogin = () => {
  try {
    return localStorage.getItem(LAST);
  } catch {
    return null;
  }
};

function Shell({ login }) {
  const navigate = useNavigate();
  useEffect(() => {
    if (!login) return;
    document.title = `@${login} · GitHub Dev Dashboard`;
    try {
      localStorage.setItem(LAST, login);
    } catch {
      /* ignora */
    }
  }, [login]);
  return (
    <div className="app">
      <Navbar login={login || lastLogin() || DEFAULT_LOGIN} />
      <main className="main">
        <Header onSearch={(name) => navigate(`/u/${name}`)} />
        <div className="content">
          <ErrorBoundary key={login}>
            <Suspense fallback={<LoadingSkeleton />}>
              <Outlet context={{ login }} />
            </Suspense>
          </ErrorBoundary>
        </div>
      </main>
    </div>
  );
}

function ProfileShell() {
  const { login } = useParams();
  return <Shell login={login} />;
}

function Home() {
  const { user, loading } = useAuth();
  if (loading) return <LoadingSkeleton />;
  return <Navigate replace to={`/u/${user?.preferences?.default_login || lastLogin() || DEFAULT_LOGIN}`} />;
}

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <FavoritesProvider>
            <Routes>
              <Route path="/" element={<Home />} />
              <Route path="/u/:login" element={<ProfileShell />}>
                <Route index element={<Overview />} />
                <Route path="repos" element={<Repositories />} />
                <Route path="analytics" element={<Analytics />} />
                <Route path="evolution" element={<Evolution />} />
                <Route path="review" element={<Review />} />
                <Route path="ai" element={<AIOpinion />} />
                <Route path="reports" element={<Reports />} />
              </Route>
              <Route element={<Shell login={null} />}>
                <Route path="/repo/:owner/:name" element={<RepoDetail />} />
                <Route path="/goals" element={<Goals />} />
                <Route path="/compare" element={<Compare />} />
                <Route path="/favorites" element={<Favorites />} />
                <Route path="/watchlist" element={<Watchlist />} />
                <Route path="/settings" element={<Settings />} />
                <Route path="/privacidade" element={<Privacy />} />
                <Route path="/termos" element={<Terms />} />
                <Route path="*" element={<StateMessage title="Página não encontrada">Use o menu para voltar.</StateMessage>} />
              </Route>
            </Routes>
          </FavoritesProvider>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
