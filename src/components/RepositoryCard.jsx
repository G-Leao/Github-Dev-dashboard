import { Link } from "react-router-dom";
import Icon from "./Icon";
import { formatNumber } from "../utils/formatters";

export default function RepositoryCard({ repo, owner, isFavorite, onToggle }) {
  const who = owner || repo.owner || repo.full_name?.split("/")[0];
  return (
    <article className="repo glass">
      <div className="repo-top">
        <h3>{who ? <Link to={`/repo/${who}/${repo.name}`}>{repo.name}</Link> : repo.name}</h3>
        <button className={`fav ${isFavorite ? "on" : ""}`} onClick={() => onToggle(repo)} aria-pressed={isFavorite}
          aria-label={isFavorite ? `Remover ${repo.name} dos favoritos` : `Adicionar ${repo.name} aos favoritos`}>
          <Icon name="star" size={18} filled={isFavorite} />
        </button>
      </div>
      <p className="muted">{repo.description || "Sem descrição."}</p>
      <div className="repo-meta muted">
        {repo.language && <span className="lang-dot">{repo.language}</span>}
        <span title="Estrelas"><Icon name="star" size={14} /> {formatNumber(repo.stars)}</span>
        <span title="Forks"><Icon name="fork" size={14} /> {formatNumber(repo.forks)}</span>
      </div>
      <a className="btn ghost" href={repo.html_url} target="_blank" rel="noreferrer">Ver no GitHub</a>
    </article>
  );
}
