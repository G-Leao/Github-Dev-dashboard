import { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import Icon from "./Icon";
import InstallApp from "./InstallApp";
import { useGithubRate } from "../services/api";

export default function Navbar({ login }) {
  const rate = useGithubRate();
  const location = useLocation();
  const [openPath, setOpenPath] = useState(null);
  const sheetOpen = openPath === location.pathname;
  const base = `/u/${login}`;

  const primary = [
    [base, "overview", "Visão geral", true, "Início"],
    [`${base}/repos`, "repos", "Repos"],
    [`${base}/ai`, "ai", "Opinião IA", false, "IA"],
  ];
  const secondary = [
    [`${base}/analytics`, "analytics", "Análise"],
    ["/compare", "compare", "Comparar"],
    [`${base}/evolution`, "evolution", "Evolução"],
    [`${base}/review`, "review", "Revisão"],
    [`${base}/reports`, "reports", "Relatórios"],
    ["/goals", "goals", "Metas"],
    ["/favorites", "favorites", "Favoritos"],
    ["/watchlist", "watch", "Acompanhar"],
    ["/settings", "settings", "Conta"],
  ];
  const moreActive = secondary.some(([to]) => location.pathname === to);

  useEffect(() => {
    if (!sheetOpen) return undefined;
    const onKey = (event) => {
      if (event.key === "Escape") setOpenPath(null);
    };
    document.addEventListener("keydown", onKey);
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, [sheetOpen]);

  const item = (extraClass = "") => ([to, icon, label, end, shortLabel]) => (
    <NavLink
      key={`${extraClass}-${to}`}
      to={to}
      end={end}
      className={({ isActive }) => `nav-item ${extraClass} ${isActive ? "active" : ""}`}
      aria-label={label}
    >
      <span className="nav-icon"><Icon name={icon} /></span>
      <span className="nav-label">
        <span className="nav-label-full">{label}</span>
        <span className="nav-label-short">{shortLabel || label}</span>
      </span>
    </NavLink>
  );

  const low = rate && rate.remaining !== null && rate.limit && rate.remaining / rate.limit < 0.15;

  return (
    <>
      <nav className="sidebar navbar glass" aria-label="Navegação principal">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">&lt;/&gt;</span>
          <span>Dev Dash<small>GITHUB INTELLIGENCE</small></span>
        </div>
        <div className="nav-list">
          <span className="nav-caption">@{login}</span>
          {primary.map(item("nav-primary"))}
          <span className="nav-caption">Geral</span>
          {secondary.map(item("nav-secondary"))}
          <button
            type="button"
            className={`nav-item nav-more ${moreActive || sheetOpen ? "active" : ""}`}
            aria-haspopup="dialog"
            aria-expanded={sheetOpen}
            onClick={() => setOpenPath(sheetOpen ? null : location.pathname)}
          >
            <span className="nav-icon"><Icon name="more" /></span>
            <span className="nav-label">Mais</span>
          </button>
        </div>
        <InstallApp />
        <div className="sidebar-footer" title="Cota restante da API do GitHub usada pelo servidor">
          <span className={`status-dot ${low ? "warn" : ""}`} />
          {rate ? ` GitHub: ${rate.remaining}/${rate.limit}` : " GitHub: aguardando"}
        </div>
      </nav>

      {sheetOpen && (
        <div className="nav-sheet-backdrop" role="presentation" onClick={() => setOpenPath(null)}>
          <div
            className="nav-sheet glass"
            role="dialog"
            aria-modal="true"
            aria-label="Mais funcionalidades"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="nav-sheet-head">
              <div>
                <p className="eyebrow">@{login}</p>
                <h2>Mais funcionalidades</h2>
              </div>
              <button
                type="button"
                className="nav-sheet-close"
                aria-label="Fechar menu"
                onClick={() => setOpenPath(null)}
              >
                <Icon name="close" size={18} />
              </button>
            </div>
            <div className="nav-sheet-grid">
              {secondary.map(item("nav-sheet-item"))}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
