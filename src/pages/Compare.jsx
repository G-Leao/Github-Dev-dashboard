import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import AiPanel from "../components/AiPanel";
import CompareSummary from "../components/CompareSummary";
import WakingHint from "../components/WakingHint";
import Icon from "../components/Icon";
import { ErrorState } from "../components/StateMessage";
import useApi from "../hooks/useApi";
import { api } from "../services/api";
import {
  bestIndex,
  compareSearchParams,
  comparisonFileName,
  comparisonMarkdown,
  readCompareQuery,
  validateCompare,
} from "../utils/compare";
import { downloadFile, formatDate, formatNumber } from "../utils/formatters";

const show = (v) =>
  v === true ? "sim" : v === false ? "não" : typeof v === "number" ? formatNumber(v) : (v ?? "—");

function ProfileSide({ item, error, input }) {
  if (!item) {
    return (
      <section className="glass card compare-side compare-side-error" role="alert">
        <h3>@{input}</h3>
        <p className="muted">{error?.message ?? "Não foi possível carregar este perfil."}</p>
        <p className="muted small">O outro lado continua visível; confira o nome e tente de novo.</p>
      </section>
    );
  }
  return (
    <section className="glass card compare-side">
      <header className="compare-head">
        {item.avatar_url && <img src={item.avatar_url} alt="" width="56" height="56" loading="lazy" />}
        <div>
          <h3>{item.name || item.login}</h3>
          <a href={item.html_url} target="_blank" rel="noreferrer">
            @{item.login}
          </a>
          {item.created_at && <p className="muted small">No GitHub desde {formatDate(item.created_at)}</p>}
        </div>
        {item.stale && <span className="chip warn">dados salvos</span>}
      </header>
      {item.bio && <p className="muted">{item.bio}</p>}
      {item.languages?.length > 0 && (
        <>
          <h4>Linguagens principais</h4>
          <ul className="compare-langs">
            {item.languages.map((lang) => (
              <li key={lang.name}>
                <span>{lang.name}</span>
                <span className="bar" aria-hidden="true">
                  <span style={{ width: `${Math.min(100, lang.percent)}%` }} />
                </span>
                <span className="muted small">{lang.percent}%</span>
              </li>
            ))}
          </ul>
          <p className="muted small">
            Percentual {item.languages_basis === "bytes" ? "por bytes de código" : "por repositórios"}, sem forks.
          </p>
        </>
      )}
      {item.top_repos?.length > 0 && (
        <>
          <h4>Repositórios em destaque</h4>
          <ul className="compare-repos">
            {item.top_repos.map((repo) => (
              <li key={repo.full_name}>
                <a href={repo.html_url} target="_blank" rel="noreferrer">
                  {repo.name}
                </a>
                <span className="muted small">
                  <Icon name="star" size={13} /> {formatNumber(repo.stars)}
                  {repo.language ? ` · ${repo.language}` : ""}
                </span>
                {repo.description && <p className="muted small">{repo.description}</p>}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function RepoSide({ item, error, input }) {
  if (!item) {
    return (
      <section className="glass card compare-side compare-side-error" role="alert">
        <h3>{input}</h3>
        <p className="muted">{error?.message ?? "Não foi possível carregar este repositório."}</p>
        <p className="muted small">O outro lado continua visível; confira o nome e tente de novo.</p>
      </section>
    );
  }
  const { repo, health } = item;
  return (
    <section className="glass card compare-side">
      <header className="compare-head">
        <div>
          <h3>
            <a href={repo.html_url} target="_blank" rel="noreferrer">
              {repo.full_name}
            </a>
          </h3>
          <p className="muted small">
            Nota de saúde {health.score}/100 · <Icon name="star" size={13} /> {formatNumber(repo.stars)} ·{" "}
            <Icon name="fork" size={13} /> {formatNumber(repo.forks)}
          </p>
        </div>
        {item.stale && <span className="chip warn">dados salvos</span>}
      </header>
      {repo.description && <p className="muted">{repo.description}</p>}
      {(repo.language || repo.topics?.length > 0) && (
        <div className="chips">
          {repo.language && <span className="chip">{repo.language}</span>}
          {repo.topics?.map((topic) => (
            <span key={topic} className="chip">
              {topic}
            </span>
          ))}
        </div>
      )}
    </section>
  );
}

export default function Compare() {
  const [searchParams, setSearchParams] = useSearchParams();
  const query = readCompareQuery(searchParams);
  // URL compartilhável é a fonte da verdade: abrir /compare?a=x&b=y já compara,
  // e voltar/avançar no navegador remonta a página com o formulário da URL.
  const queryKey = query ? `${query.mode}:${query.a}:${query.b}` : "";
  return <ComparePage key={queryKey} query={query} setSearchParams={setSearchParams} />;
}

function ComparePage({ query, setSearchParams }) {
  const [mode, setMode] = useState(query?.mode ?? "profiles");
  const [form, setForm] = useState({ a: query?.a ?? "", b: query?.b ?? "" });
  const [formError, setFormError] = useState(null);
  const [copied, setCopied] = useState(false);

  const { data, error, loading, reload } = useApi(
    (s) => (query.mode === "profiles" ? api.compareProfiles(query.a, query.b, s) : api.compareRepos(query.a, query.b, s)),
    [query?.a, query?.b, query?.mode],
    { enabled: !!query },
  );

  const submit = (e) => {
    e.preventDefault();
    const checked = validateCompare(form.a, form.b, mode);
    if (checked.error) {
      setFormError(checked.error);
      return;
    }
    setFormError(null);
    setCopied(false);
    setSearchParams(compareSearchParams({ mode, ...checked }));
  };

  const swap = () => {
    const next = { a: form.b, b: form.a };
    setForm(next);
    setFormError(null);
    if (query) {
      const checked = validateCompare(next.a, next.b, mode);
      if (!checked.error) setSearchParams(compareSearchParams({ mode, ...checked }));
    }
  };

  const downloadMarkdown = () => {
    const markdown = comparisonMarkdown({
      mode: query.mode,
      inputs,
      items: data.items,
      errors: data.errors,
      rows: data.rows,
      summary: data.summary,
      url: window.location.href,
      generatedAt: new Date().toLocaleDateString("pt-BR"),
    });
    downloadFile(comparisonFileName(query.mode, query.a, query.b), markdown, "text/markdown");
  };

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  const ph = mode === "profiles" ? ["usuário A", "usuário B"] : ["dono/repositório A", "dono/repositório B"];
  const inputs = query ? [query.a, query.b] : [];
  const names =
    data &&
    data.items.map((item, i) =>
      query.mode === "profiles" ? `@${item?.login ?? inputs[i]}` : (item?.repo.full_name ?? inputs[i]),
    );
  const bothOk = data && data.items.every(Boolean);

  return (
    <div className="stack">
      <h2>Comparar</h2>
      <form className="filters" onSubmit={submit} noValidate>
        <select
          value={mode}
          onChange={(e) => {
            setMode(e.target.value);
            setFormError(null);
          }}
          aria-label="Tipo de comparação"
          disabled={loading && !!query}
        >
          <option value="profiles">Perfis</option>
          <option value="repos">Repositórios</option>
        </select>
        <input
          value={form.a}
          onChange={(e) => setForm({ ...form, a: e.target.value })}
          placeholder={ph[0]}
          aria-label={ph[0]}
          maxLength={200}
          autoComplete="off"
        />
        <button
          className="btn compare-swap"
          type="button"
          onClick={swap}
          disabled={loading && !!query}
          aria-label="Inverter os lados"
          title="Inverter os lados"
        >
          <Icon name="swap" size={18} />
        </button>
        <input
          value={form.b}
          onChange={(e) => setForm({ ...form, b: e.target.value })}
          placeholder={ph[1]}
          aria-label={ph[1]}
          maxLength={200}
          autoComplete="off"
        />
        <button className="btn" type="submit" disabled={loading && !!query}>
          {loading && query ? "Comparando..." : "Comparar"}
        </button>
        {query && (
          <button className="btn" type="button" onClick={copyLink}>
            {copied ? "Link copiado" : "Copiar link"}
          </button>
        )}
        {data && !loading && (
          <button className="btn" type="button" onClick={downloadMarkdown}>
            Baixar Markdown
          </button>
        )}
      </form>
      {formError && (
        <p className="notice" role="alert">
          {formError}
        </p>
      )}
      {!query && !formError && (
        <p className="muted">
          Informe dois {mode === "repos" ? "repositórios (dono/nome ou URL)" : "usuários do GitHub (nome, @nome ou URL)"}{" "}
          para ver os dois lados em paralelo. O link da página guarda a comparação e pode ser compartilhado.
        </p>
      )}
      {query && loading && (
        <>
          <div className="compare-sides" role="status" aria-label="Comparando">
            <div className="sk glass" style={{ height: 220 }} />
            <div className="sk glass" style={{ height: 220 }} />
          </div>
          <WakingHint />
        </>
      )}
      {query && error && <ErrorState error={error} onRetry={reload} />}
      {data && !loading && (
        <>
          <div className="compare-sides">
            {data.items.map((item, i) =>
              query.mode === "profiles" ? (
                <ProfileSide key={inputs[i]} item={item} error={data.errors?.[i]} input={inputs[i]} />
              ) : (
                <RepoSide key={inputs[i]} item={item} error={data.errors?.[i]} input={inputs[i]} />
              ),
            )}
          </div>
          <section className="glass card">
            <table className="compare-table">
              <thead>
                <tr>
                  <th scope="col">Métrica</th>
                  {names.map((n) => (
                    <th key={n} scope="col">
                      {n}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((r) => {
                  const best = bestIndex(r);
                  return (
                    <tr key={r.label}>
                      <th scope="row">{r.label}</th>
                      {r.values.map((v, i) => (
                        <td key={i} className={best === i ? "best" : ""}>
                          {show(v)}
                          {best === i && <span className="visually-hidden"> (melhor)</span>}
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <p className="muted small">Destaque verde indica o melhor valor por métrica; não é um veredito sobre qualidade.</p>
          </section>
          {query.mode === "profiles" && bothOk && (
            <AiPanel
              title="Comparação com IA"
              label="Comparar com IA"
              body={{ login: query.a, kind: "compare", other: query.b }}
              fallback={<CompareSummary summary={data.summary} />}
            />
          )}
          {query.mode === "repos" && bothOk && <CompareSummary summary={data.summary} />}
        </>
      )}
    </div>
  );
}
