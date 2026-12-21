import { filterRepos } from "../utils/repoFilters";
import { bestIndex } from "../utils/compare";

const repos = [
  { id: 1, name: "alpha", language: "Python", stars: 5, is_fork: false, pushed_at: "2026-01-01" },
  { id: 2, name: "beta", language: "JavaScript", stars: 9, is_fork: false, pushed_at: "2026-03-01" },
  { id: 3, name: "gamma-fork", language: "Python", stars: 1, is_fork: true, pushed_at: "2026-02-01" },
];
const base = { query: "", language: "all", sort: "stars", forks: true };

describe("filterRepos", () => {
  it("ordena por estrelas, recência e nome", () => {
    expect(filterRepos(repos, base).map((r) => r.name)).toEqual(["beta", "alpha", "gamma-fork"]);
    expect(filterRepos(repos, { ...base, sort: "recent" }).map((r) => r.name)).toEqual(["beta", "gamma-fork", "alpha"]);
    expect(filterRepos(repos, { ...base, sort: "name" }).map((r) => r.name)).toEqual(["alpha", "beta", "gamma-fork"]);
  });
  it("filtra por texto, linguagem e forks", () => {
    expect(filterRepos(repos, { ...base, query: "ALP" }).map((r) => r.id)).toEqual([1]);
    expect(filterRepos(repos, { ...base, language: "Python" })).toHaveLength(2);
    expect(filterRepos(repos, { ...base, forks: false }).map((r) => r.id)).toEqual([2, 1]);
  });
  it("não altera a lista original", () => {
    const copy = [...repos];
    filterRepos(repos, base);
    expect(repos).toEqual(copy);
  });
});

describe("bestIndex", () => {
  it("escolhe o melhor valor conforme a direção", () => {
    expect(bestIndex({ better: "higher", values: [3, 5] })).toBe(1);
    expect(bestIndex({ better: "lower", values: [3, 5] })).toBe(0);
  });
  it("não destaca empates, booleanos ou métricas sem direção", () => {
    expect(bestIndex({ better: "higher", values: [4, 4] })).toBe(-1);
    expect(bestIndex({ better: null, values: [1, 2] })).toBe(-1);
    expect(bestIndex({ better: "higher", values: [true, false] })).toBe(-1);
  });
});
