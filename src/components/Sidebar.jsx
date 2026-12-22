import { NavLink } from "react-router-dom";
import Icon from "./Icon";
import { useGithubRate } from "../services/api";

export default function Sidebar({ login }) {
  const rate = useGithubRate();
  const base = `/u/${login}`;
  const profileItems = [
    [base, "overview", "Overview", true],
    [`${base}/repos`, "repos", "Repos"],
    [`${base}/analytics`, "analytics", "Analytics"],
    [`${base}/evolution`, "evolution", "Evolução"],
    [`${base}/review`, "review", "Revisão"],
    [`${base}/ai`, "ai", "AI Opinion"],
    [`${base}/reports`, "reports", "Relatórios"],
  ];
  const general = [
    ["/goals", "goals", "Metas"],
    ["/compare", "compare", "Comparar"],
    ["/favorites", "favorites", "Favoritos"],
    ["/watchlist", "watch", "Acompanhar"],
    ["/settings", "settings", "Conta"],
  ];
  const item = ([to, icon, label, end]) => (
    <NavLink key={to} to={to} end={end} className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`} title={label}>
      <span className="nav-icon"><Icon name={icon} /></span>
      <span className="nav-label">{label}</span>
    </NavLink>
  );
  const low = rate && rate.remaining !== null && rate.limit && rate.remaining / rate.limit < 0.15;

  return (
    <nav className="sidebar glass" aria-label="Navegação principal">
      <div className="brand">
        <span className="brand-mark" aria-hidden="true">&lt;/&gt;</span>
        <span>Dev Dash<small>GITHUB INTELLIGENCE</small></span>
      </div>
      <div className="nav-list">
        <span className="nav-caption">@{login}</span>
        {profileItems.map(item)}
        <span className="nav-caption">Geral</span>
        {general.map(item)}
      </div>
      <div className="sidebar-footer" title="Cota restante da API do GitHub usada pelo servidor">
        <span className={`status-dot ${low ? "warn" : ""}`} />
        {rate ? ` GitHub: ${rate.remaining}/${rate.limit}` : " GitHub: aguardando"}
      </div>
    </nav>
  );
}
