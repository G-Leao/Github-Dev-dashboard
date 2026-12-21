import { useState } from "react";
import AiPanel from "../components/AiPanel";
import { ErrorState } from "../components/StateMessage";
import useApi from "../hooks/useApi";
import { api } from "../services/api";

import { bestIndex } from "../utils/compare";

const show = (v) => (v === true ? "sim" : v === false ? "não" : v ?? "—");

export default function Compare() {
  const [mode, setMode] = useState("profiles");
  const [form, setForm] = useState({ a: "", b: "" });
  const [query, setQuery] = useState(null);
  const { data, error, loading, reload } = useApi(
    (s) => (query.mode === "profiles" ? api.compareProfiles(query.a, query.b, s) : api.compareRepos(query.a, query.b, s)),
    [query?.a, query?.b, query?.mode], { enabled: !!query });

  const clean = (v) => v.trim().replace(/^@/, "").replace(/^https:\/\/github\.com\//, "");
  const submit = (e) => {
    e.preventDefault();
    if (form.a.trim() && form.b.trim()) setQuery({ mode, a: clean(form.a), b: clean(form.b) });
  };
  const ph = mode === "profiles" ? ["usuário A", "usuário B"] : ["dono/repositório A", "dono/repositório B"];
  const names = data && (query.mode === "profiles" ? data.items.map((i) => `@${i.login}`) : data.items.map((i) => i.repo.full_name));

  return (
    <div className="stack">
      <h2>Comparar</h2>
      <form className="filters" onSubmit={submit}>
        <select value={mode} onChange={(e) => { setMode(e.target.value); setQuery(null); }} aria-label="Tipo de comparação">
          <option value="profiles">Perfis</option><option value="repos">Repositórios</option>
        </select>
        <input value={form.a} onChange={(e) => setForm({ ...form, a: e.target.value })} placeholder={ph[0]} aria-label={ph[0]} maxLength={120} />
        <input value={form.b} onChange={(e) => setForm({ ...form, b: e.target.value })} placeholder={ph[1]} aria-label={ph[1]} maxLength={120} />
        <button className="btn" type="submit">Comparar</button>
      </form>
      {query && loading && <p className="muted" role="status">Comparando...</p>}
      {query && error && <ErrorState error={error} onRetry={reload} />}
      {data && (
        <>
          <section className="glass card">
            <table className="compare-table">
              <thead><tr><th scope="col">Métrica</th>{names.map((n) => <th key={n} scope="col">{n}</th>)}</tr></thead>
              <tbody>
                {data.rows.map((r) => {
                  const best = bestIndex(r);
                  return (
                    <tr key={r.label}>
                      <th scope="row">{r.label}</th>
                      {r.values.map((v, i) => <td key={i} className={best === i ? "best" : ""}>{show(v)}{best === i && <span className="visually-hidden"> (melhor)</span>}</td>)}
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <p className="muted small">Destaque verde indica o melhor valor por métrica; não é um veredito sobre qualidade.</p>
          </section>
          {query.mode === "profiles" && (
            <AiPanel title="Comparação com IA" label="Comparar com IA" body={{ login: query.a, kind: "compare", other: query.b }} />
          )}
        </>
      )}
    </div>
  );
}
