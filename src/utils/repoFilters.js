export const SORTS = {
  stars: (a, b) => b.stars - a.stars,
  recent: (a, b) => new Date(b.pushed_at || 0) - new Date(a.pushed_at || 0),
  name: (a, b) => a.name.localeCompare(b.name),
};

export function filterRepos(repos, { query, language, sort, forks }) {
  return repos
    .filter((r) => forks || !r.is_fork)
    .filter((r) => r.name.toLowerCase().includes(query.toLowerCase()))
    .filter((r) => language === "all" || r.language === language)
    .sort(SORTS[sort]);
}

