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

/** Monta os parâmetros da URL compartilhável (mode só aparece para repositórios). */
export function compareSearchParams({ mode, a, b }) {
  const params = new URLSearchParams({ a, b });
  if (mode === "repos") params.set("mode", "repos");
  return params;
}
