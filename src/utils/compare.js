export function bestIndex(row) {
  if (!row.better || row.values.some((v) => typeof v !== "number")) return -1;
  const [a, b] = row.values;
  if (a === b) return -1;
  return (row.better === "higher" ? a > b : a < b) ? 0 : 1;
}

const LOGIN_RE = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$/;
const REPO_RE = /^[A-Za-z0-9._-]+$/;

/** Limpa o que a pessoa colou: login puro, @login ou URL do GitHub. */
export function cleanCompareInput(value, mode = "profiles") {
  let text = String(value ?? "").trim();
  text = text.replace(/^https?:\/\/(www\.)?github\.com\//i, "").replace(/^github\.com\//i, "");
  text = text.split(/[?#]/)[0].replace(/^@/, "");
  const parts = text.split("/").filter(Boolean);
  if (mode === "repos") {
    if (parts.length < 2) return parts.join("/");
    return `${parts[0].replace(/^@/, "")}/${parts[1].replace(/\.git$/i, "")}`;
  }
  return parts[0] ?? "";
}

/**
 * Valida os dois lados já limpos.
 * Devolve { a, b } prontos para a API ou { error } com mensagem amigável.
 */
export function validateCompare(rawA, rawB, mode = "profiles") {
  const a = cleanCompareInput(rawA, mode);
  const b = cleanCompareInput(rawB, mode);
  const noun = mode === "repos" ? "repositório" : "perfil";
  if (!a && !b) return { error: `Preencha os dois lados para comparar ${noun}s.` };
  if (!a) return { error: `Preencha o primeiro ${noun} (lado A).` };
  if (!b) return { error: `Preencha o segundo ${noun} (lado B).` };
  if (mode === "repos") {
    for (const [side, value] of [["A", a], ["B", b]]) {
      const [owner, name] = value.split("/");
      if (!owner || !name || !LOGIN_RE.test(owner) || owner.includes("--") || !REPO_RE.test(name)) {
        return { error: `O lado ${side} precisa estar no formato dono/repositório (ou cole a URL do GitHub).` };
      }
    }
    if (a.toLowerCase() === b.toLowerCase()) {
      return { error: "Informe dois repositórios diferentes para comparar." };
    }
  } else {
    for (const [side, value] of [["A", a], ["B", b]]) {
      if (!LOGIN_RE.test(value) || value.includes("--")) {
        return { error: `O lado ${side} não parece um usuário do GitHub. Confira o nome ou cole a URL do perfil.` };
      }
    }
    if (a.toLowerCase() === b.toLowerCase()) {
      return { error: "Informe dois perfis diferentes para comparar." };
    }
  }
  return { a, b };
}

/** Lê ?a=&b=&mode= da URL compartilhável; devolve null se não houver comparação válida. */
export function readCompareQuery(params) {
  const mode = params.get("mode") === "repos" ? "repos" : "profiles";
  const a = params.get("a");
  const b = params.get("b");
  if (!a || !b) return null;
  const checked = validateCompare(a, b, mode);
  if (checked.error) return null;
  return { mode, a: checked.a, b: checked.b };
}

const mdCell = (value) => String(value ?? "").replace(/\|/g, "\\|").replace(/\s*\n\s*/g, " ");

const mdValue = (value) =>
  value === true
    ? "sim"
    : value === false
      ? "não"
      : typeof value === "number"
        ? new Intl.NumberFormat("pt-BR").format(value)
        : mdCell(value ?? "sem dado");

const slugPart = (value) =>
  String(value ?? "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");

/** Nome do arquivo da exportação, ex.: comparacao-octo-vs-other.md */
export function comparisonFileName(mode, a, b) {
  return `comparacao-${slugPart(a)}-vs-${slugPart(b)}.md`;
}

function profileMarkdown(item, error, input) {
  if (!item) {
    return [`## @${input}`, "", `Não foi possível carregar este perfil: ${error?.message ?? "erro desconhecido."}`];
  }
  const lines = [`## ${mdCell(item.name || item.login)} ([@${item.login}](${item.html_url}))`, ""];
  if (item.bio) lines.push(mdCell(item.bio), "");
  if (item.created_at) {
    const since = new Date(item.created_at).toLocaleDateString("pt-BR", { month: "long", year: "numeric" });
    lines.push(`No GitHub desde ${since}.`, "");
  }
  if (item.stale) lines.push("Dados salvos exibidos porque o GitHub não respondeu na hora da consulta.", "");
  if (item.languages?.length) {
    lines.push("### Linguagens principais", "");
    for (const lang of item.languages) lines.push(`- ${mdCell(lang.name)}: ${lang.percent}%`);
    lines.push(
      "",
      `Percentual ${item.languages_basis === "bytes" ? "por bytes de código" : "por repositórios"}, sem forks.`,
      "",
    );
  }
  if (item.top_repos?.length) {
    lines.push("### Repositórios em destaque", "");
    for (const repo of item.top_repos) {
      const meta = [`${mdValue(repo.stars)} estrelas`, repo.language].filter(Boolean).join(", ");
      lines.push(`- [${mdCell(repo.full_name)}](${repo.html_url}) (${meta})`);
      if (repo.description) lines.push(`  ${mdCell(repo.description)}`);
    }
    lines.push("");
  }
  return lines;
}

function repoMarkdown(item, error, input) {
  if (!item) {
    return [`## ${input}`, "", `Não foi possível carregar este repositório: ${error?.message ?? "erro desconhecido."}`];
  }
  const { repo, health } = item;
  const lines = [`## [${mdCell(repo.full_name)}](${repo.html_url})`, ""];
  if (repo.description) lines.push(mdCell(repo.description), "");
  lines.push(
    `- Nota de saúde: ${health.score}/100 (sinais estruturais, não qualidade do código)`,
    `- Estrelas: ${mdValue(repo.stars)}`,
    `- Forks: ${mdValue(repo.forks)}`,
  );
  if (repo.language) lines.push(`- Linguagem principal: ${mdCell(repo.language)}`);
  if (repo.topics?.length) lines.push(`- Tópicos: ${repo.topics.map(mdCell).join(", ")}`);
  if (item.stale) lines.push("- Dados salvos exibidos porque o GitHub não respondeu na hora da consulta.");
  lines.push("");
  return lines;
}

/**
 * Exporta a comparação já carregada como Markdown, no mesmo espírito do
 * relatório de evolução: tabela de métricas com o melhor valor em negrito,
 * resumo dos números (sem IA) quando existe e o link compartilhável para
 * reproduzir a comparação. Um lado que falhou entra com o erro, sem apagar
 * o outro. Nada aqui chama a API de novo.
 */
export function comparisonMarkdown({ mode, inputs, items, errors = [], rows = [], summary, url, generatedAt }) {
  const names = items.map((item, i) =>
    mode === "profiles" ? `@${item?.login ?? inputs[i]}` : (item?.repo.full_name ?? inputs[i]),
  );
  const title =
    mode === "profiles" ? `Comparação de perfis: ${names[0]} × ${names[1]}` : `Comparação de repositórios: ${names[0]} × ${names[1]}`;
  const lines = [`# ${title}`, ""];
  if (generatedAt) lines.push(`Gerado em ${generatedAt} pelo GitHub Dev Dashboard.`, "");
  items.forEach((item, i) => {
    lines.push(...(mode === "profiles" ? profileMarkdown(item, errors[i], inputs[i]) : repoMarkdown(item, errors[i], inputs[i])));
    lines.push("");
  });
  if (rows.length) {
    lines.push("## Métricas lado a lado", "", `| Métrica | ${names.map(mdCell).join(" | ")} |`, "| --- | --- | --- |");
    for (const row of rows) {
      const best = bestIndex(row);
      const cells = row.values.map((value, i) => (best === i ? `**${mdValue(value)}**` : mdValue(value)));
      lines.push(`| ${mdCell(row.label)} | ${cells.join(" | ")} |`);
    }
    lines.push("", "Valor em negrito é o melhor da métrica; isso não é um veredito sobre qualidade.", "");
  }
  if (summary?.lines?.length) {
    lines.push("## Resumo dos números (sem IA)", "");
    for (const line of summary.lines) lines.push(`- ${mdCell(line)}`);
    if (summary.note) lines.push("", mdCell(summary.note));
    lines.push("");
  }
  if (url) lines.push(`Comparação no dashboard: ${url}`, "");
  return lines.join("\n").trimEnd() + "\n";
}

/** Monta os parâmetros da URL compartilhável (mode só aparece para repositórios). */
export function compareSearchParams({ mode, a, b }) {
  const params = new URLSearchParams({ a, b });
  if (mode === "repos") params.set("mode", "repos");
  return params;
}
