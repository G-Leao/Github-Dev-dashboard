import { useMemo, useState } from "react";
import { useOutletContext } from "react-router-dom";
import RepositoryCard from "../components/RepositoryCard";
import LoadingSkeleton from "../components/LoadingSkeleton";
import { ErrorState } from "../components/StateMessage";
import useApi from "../hooks/useApi";
import { api } from "../services/api";
import { useFavorites } from "../context/favorites";

import { filterRepos } from "../utils/repoFilters";

export function RepositoryList({ repos, owner }) {
  const { isFavorite, toggle } = useFavorites();
  const [query, setQuery] = useState("");
  const [language, setLanguage] = useState("all");
  const [sort, setSort] = useState("stars");
  const [forks, setForks] = useState(true);
  const languages = useMemo(() => [...new Set(repos.map((r) => r.language).filter(Boolean))].sort(), [repos]);
  const list = useMemo(() => filterRepos(repos, { query, language, sort, forks }), [repos, query, language, sort, forks]);

  return (
    <div className="stack">
      <h2>Repositórios ({list.length})</h2>
      <div className="filters">
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Buscar repositório..." aria-label="Buscar repositório" />
        <select value={language} onChange={(e) => setLanguage(e.target.value)} aria-label="Linguagem">
          <option value="all">Todas as linguagens</option>
          {languages.map((l) => <option key={l}>{l}</option>)}
        </select>
        <select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Ordenar por">
          <option value="stars">Mais estrelas</option>
          <option value="recent">Push mais recente</option>
          <option value="name">Nome (A–Z)</option>
        </select>
        <label className="check"><input type="checkbox" checked={forks} onChange={(e) => setForks(e.target.checked)} /> Incluir forks</label>
      </div>
      {list.length === 0 ? (
        <p className="muted glass card">Nenhum repositório encontrado com esses filtros.</p>
      ) : (
        <div className="grid-cards">
          {list.map((r) => <RepositoryCard key={r.id} repo={r} owner={owner} isFavorite={isFavorite(r.id)} onToggle={toggle} />)}
        </div>
      )}
    </div>
  );
}

export default function Repositories() {
  const { login } = useOutletContext();
  const { data, error, loading, reload } = useApi((s) => api.repos(login, s), [login]);
  if (loading) return <LoadingSkeleton />;
  if (error) return <ErrorState error={error} onRetry={reload} />;
  return <RepositoryList repos={data.items} owner={login} />;
}
