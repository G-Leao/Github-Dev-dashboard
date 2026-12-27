import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { vi } from "vitest";
import { AuthContext } from "../context/auth";
import Compare from "../pages/Compare";
import { api } from "../services/api";
import { streamAsk } from "../services/aiApi";
import {
  cleanCompareInput,
  compareSearchParams,
  comparisonFileName,
  comparisonMarkdown,
  readCompareQuery,
  validateCompare,
} from "../utils/compare";
import { downloadFile } from "../utils/formatters";

vi.mock("../services/api", async (orig) => {
  const real = await orig();
  return { ...real, api: { compareProfiles: vi.fn(), compareRepos: vi.fn(), aiQuota: vi.fn() } };
});

vi.mock("../services/aiApi", () => ({ streamAsk: vi.fn() }));

vi.mock("../utils/formatters", async (orig) => ({ ...(await orig()), downloadFile: vi.fn() }));

const side = (over = {}) => ({
  login: "octo",
  name: "Octo Cat",
  bio: "Dev",
  avatar_url: "http://a/x.png",
  html_url: "https://github.com/octo",
  followers: 10,
  following: 3,
  public_repos: 3,
  own_repos: 2,
  stars: 6,
  forks: 1,
  created_at: "2020-01-01T00:00:00Z",
  account_age_days: 2000,
  languages: [
    { name: "Python", percent: 67, value: 2 },
    { name: "JavaScript", percent: 33, value: 1 },
  ],
  languages_basis: "repos",
  top_repos: [
    {
      name: "alpha",
      full_name: "octo/alpha",
      description: "desc alpha",
      language: "Python",
      stars: 5,
      forks: 0,
      html_url: "https://github.com/octo/alpha",
    },
  ],
  review_score: 80,
  stale: false,
  ...over,
});

const payload = (over = {}) => ({
  items: [side(), side({ login: "other", name: "Other Dev", html_url: "https://github.com/other" })],
  errors: [null, null],
  rows: [
    { label: "Seguidores", values: [10, 4], better: "higher" },
    { label: "Seguindo", values: [3, 9], better: null },
  ],
  languages: [[], []],
  summary: {
    lines: ["@octo lidera em 1 de 1 métricas comparáveis; @other, em 0.", "Seguidores: @octo 10 × @other 4 — lidera @octo."],
    wins: [1, 0],
    ties: [],
    compared: 1,
    note: "Resumo calculado dos números da tabela, sem IA.",
  },
  ...over,
});

function LocationProbe() {
  const location = useLocation();
  return <output data-testid="url">{location.pathname + location.search}</output>;
}

const renderPage = (entry = "/compare", user = null) =>
  render(
    <MemoryRouter initialEntries={[entry]}>
      <AuthContext.Provider value={{ user, loading: false, openLogin: vi.fn() }}>
        <Routes>
          <Route path="/compare" element={<Compare />} />
        </Routes>
        <LocationProbe />
      </AuthContext.Provider>
    </MemoryRouter>,
  );

describe("utils de comparação", () => {
  it("limpa @, URL do GitHub e sufixo .git", () => {
    expect(cleanCompareInput("@Octo")).toBe("Octo");
    expect(cleanCompareInput("https://github.com/octo?tab=repositories")).toBe("octo");
    expect(cleanCompareInput("https://github.com/octo/alpha/tree/main", "repos")).toBe("octo/alpha");
    expect(cleanCompareInput("octo/alpha.git", "repos")).toBe("octo/alpha");
  });

  it("valida vazios, mesmo perfil e formato", () => {
    expect(validateCompare("", "").error).toMatch(/dois lados/);
    expect(validateCompare("octo", "").error).toMatch(/lado B/);
    expect(validateCompare("octo", "@OCTO").error).toMatch(/diferentes/);
    expect(validateCompare("octo", "inválido!").error).toMatch(/lado B/);
    expect(validateCompare("octo", "semformato", "repos").error).toMatch(/dono\/repositório/);
    expect(validateCompare("https://github.com/octo", "other")).toEqual({ a: "octo", b: "other" });
  });

  it("lê e monta a URL compartilhável", () => {
    expect(readCompareQuery(new URLSearchParams("a=octo&b=other"))).toEqual({
      mode: "profiles",
      a: "octo",
      b: "other",
    });
    expect(readCompareQuery(new URLSearchParams("a=octo"))).toBeNull();
    expect(readCompareQuery(new URLSearchParams("a=octo&b=octo"))).toBeNull();
    expect(compareSearchParams({ mode: "profiles", a: "octo", b: "other" }).toString()).toBe("a=octo&b=other");
    expect(compareSearchParams({ mode: "repos", a: "o/a", b: "o/b" }).toString()).toContain("mode=repos");
  });
});

describe("página Comparar", () => {
  beforeEach(() => vi.clearAllMocks());

  it("abre direto pela URL compartilhável e mostra lados, linguagens e destaques", async () => {
    api.compareProfiles.mockResolvedValue(payload());
    renderPage("/compare?a=octo&b=other");
    expect(await screen.findByText("Octo Cat")).toBeInTheDocument();
    expect(api.compareProfiles).toHaveBeenCalledWith("octo", "other", expect.anything());
    expect(screen.getAllByText("@octo").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Python").length).toBeGreaterThan(0);
    expect(screen.getAllByText("67%").length).toBeGreaterThan(0);
    expect(screen.getAllByText("desc alpha").length).toBeGreaterThan(0);
    expect(screen.getByText("Seguidores")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Copiar link" })).toBeInTheDocument();
  });

  it("um lado com erro não apaga o outro", async () => {
    api.compareProfiles.mockResolvedValue(
      payload({
        items: [side(), null],
        errors: [null, { input: "naoexiste", code: "NOT_FOUND", message: "Usuário não encontrado no GitHub.", status: 404 }],
        rows: [{ label: "Seguidores", values: [10, null], better: "higher" }],
      }),
    );
    renderPage("/compare?a=octo&b=naoexiste");
    expect(await screen.findByText("Octo Cat")).toBeInTheDocument();
    expect(screen.getByText("Usuário não encontrado no GitHub.")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
  });

  it("valida no formulário sem chamar a API e grava a URL ao comparar", async () => {
    api.compareProfiles.mockResolvedValue(payload());
    const user = userEvent.setup();
    renderPage();
    await user.click(screen.getByRole("button", { name: "Comparar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/dois lados/);
    expect(api.compareProfiles).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText("usuário A"), "https://github.com/octo");
    await user.type(screen.getByLabelText("usuário B"), "@other");
    await user.click(screen.getByRole("button", { name: "Comparar" }));
    expect(await screen.findByText("Octo Cat")).toBeInTheDocument();
    expect(screen.getByTestId("url")).toHaveTextContent("/compare?a=octo&b=other");
  });

  it("inverter os lados troca formulário e URL", async () => {
    api.compareProfiles.mockResolvedValue(payload());
    const user = userEvent.setup();
    renderPage("/compare?a=octo&b=other");
    expect(await screen.findByText("Octo Cat")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Inverter os lados" }));
    await waitFor(() => expect(screen.getByTestId("url")).toHaveTextContent("/compare?a=other&b=octo"));
    expect(screen.getByLabelText("usuário A")).toHaveValue("other");
    expect(screen.getByLabelText("usuário B")).toHaveValue("octo");
  });
});


describe("Fase 3: opinião da IA e resumo sem IA", () => {
  beforeEach(() => vi.clearAllMocks());

  it("deslogado vê o resumo dos números (sem IA) em vez de só o pedido de login", async () => {
    api.compareProfiles.mockResolvedValue(payload());
    renderPage("/compare?a=octo&b=other");
    expect(await screen.findByText("Resumo dos números (sem IA)")).toBeInTheDocument();
    expect(screen.getByText(/lidera em 1 de 1 métricas comparáveis/)).toBeInTheDocument();
    expect(screen.getByText(/Entre para continuar/)).toBeInTheDocument();
  });

  it("IA não configurada no servidor mostra o resumo sem precisar clicar", async () => {
    api.compareProfiles.mockResolvedValue(payload());
    api.aiQuota.mockResolvedValue({ configured: false, model: "gemini-3.5-flash-lite" });
    renderPage("/compare?a=octo&b=other", { id: 1, name: "Gustavo" });
    expect(await screen.findByText(/A IA não está configurada neste servidor/)).toBeInTheDocument();
    expect(screen.getByText("Resumo dos números (sem IA)")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Comparar com IA" })).not.toBeInTheDocument();
    expect(streamAsk).not.toHaveBeenCalled();
  });

  it("erro/cota na geração cai para o resumo dos números", async () => {
    api.compareProfiles.mockResolvedValue(payload());
    api.aiQuota.mockResolvedValue({ configured: true });
    streamAsk.mockImplementation(async (body, { onEvent }) => {
      onEvent("error", { code: "AI_QUOTA", message: "limite" });
    });
    const user = userEvent.setup();
    renderPage("/compare?a=octo&b=other", { id: 1, name: "Gustavo" });
    await user.click(await screen.findByRole("button", { name: "Comparar com IA" }));
    expect(await screen.findByText(/limite diário de análises/)).toBeInTheDocument();
    expect(screen.getByText("Resumo dos números (sem IA)")).toBeInTheDocument();
    expect(screen.getByText(/Seguidores: @octo 10/)).toBeInTheDocument();
  });

  it("com IA funcionando, a opinião aparece e o resumo fica recolhido", async () => {
    api.compareProfiles.mockResolvedValue(payload());
    api.aiQuota.mockResolvedValue({ configured: true });
    streamAsk.mockImplementation(async (body, { onEvent }) => {
      onEvent("delta", { text: "Os dois têm perfis diferentes." });
      onEvent("done", { cached: false, truncated: false });
    });
    const user = userEvent.setup();
    renderPage("/compare?a=octo&b=other", { id: 1, name: "Gustavo" });
    await user.click(await screen.findByRole("button", { name: "Comparar com IA" }));
    expect(await screen.findByText(/Os dois têm perfis diferentes/)).toBeInTheDocument();
    expect(streamAsk).toHaveBeenCalledWith(
      { login: "octo", kind: "compare", other: "other" },
      expect.anything(),
    );
    expect(screen.getByText("Ver o resumo dos números (sem IA)")).toBeInTheDocument();
  });
});

describe("Fase 4: exportar a comparação em Markdown", () => {
  beforeEach(() => vi.clearAllMocks());

  it("perfis: tabela com melhor em negrito, linguagens, destaques e resumo sem IA", () => {
    const data = payload();
    const md = comparisonMarkdown({
      mode: "profiles",
      inputs: ["octo", "other"],
      items: data.items,
      errors: data.errors,
      rows: data.rows,
      summary: data.summary,
      url: "https://exemplo.test/compare?a=octo&b=other",
      generatedAt: "27/12/2026",
    });
    expect(md).toContain("# Comparação de perfis: @octo × @other");
    expect(md).toContain("## Octo Cat ([@octo](https://github.com/octo))");
    expect(md).toContain("- Python: 67%");
    expect(md).toContain("[octo/alpha](https://github.com/octo/alpha) (5 estrelas, Python)");
    expect(md).toContain("| Seguidores | **10** | 4 |");
    expect(md).toContain("| Seguindo | 3 | 9 |");
    expect(md).toContain("## Resumo dos números (sem IA)");
    expect(md).toContain("Comparação no dashboard: https://exemplo.test/compare?a=octo&b=other");
    expect(comparisonFileName("profiles", "octo", "other")).toBe("comparacao-octo-vs-other.md");
  });

  it("repositórios: saúde, tópicos e nome de arquivo com dono", () => {
    const item = (full) => ({
      repo: {
        full_name: full,
        html_url: `https://github.com/${full}`,
        description: "faz | coisas",
        stars: 1200,
        forks: 30,
        language: "JavaScript",
        topics: ["dashboard"],
      },
      health: { score: 82 },
      stale: false,
    });
    const md = comparisonMarkdown({
      mode: "repos",
      inputs: ["octo/alpha", "other/beta"],
      items: [item("octo/alpha"), item("other/beta")],
      rows: [{ label: "Estrelas", values: [1200, 900], better: "higher" }],
      summary: null,
    });
    expect(md).toContain("# Comparação de repositórios: octo/alpha × other/beta");
    expect(md).toContain("Nota de saúde: 82/100");
    expect(md).toContain("Tópicos: dashboard");
    expect(md).toContain("faz \\| coisas");
    expect(md).toContain("| Estrelas | **1.200** | 900 |");
    expect(comparisonFileName("repos", "octo/alpha", "other/beta")).toBe("comparacao-octo-alpha-vs-other-beta.md");
  });

  it("um lado com erro entra com a mensagem e não apaga o outro", () => {
    const data = payload({
      items: [side(), null],
      errors: [null, { message: "Usuário não encontrado no GitHub." }],
      rows: [{ label: "Seguidores", values: [10, null], better: "higher" }],
      summary: null,
    });
    const md = comparisonMarkdown({
      mode: "profiles",
      inputs: ["octo", "naoexiste"],
      items: data.items,
      errors: data.errors,
      rows: data.rows,
      summary: data.summary,
    });
    expect(md).toContain("## Octo Cat");
    expect(md).toContain("## @naoexiste");
    expect(md).toContain("Não foi possível carregar este perfil: Usuário não encontrado no GitHub.");
    expect(md).toContain("| Seguidores | 10 | sem dado |");
  });

  it("botão Baixar Markdown baixa o arquivo da comparação carregada", async () => {
    api.compareProfiles.mockResolvedValue(payload());
    const user = userEvent.setup();
    renderPage("/compare?a=octo&b=other");
    await user.click(await screen.findByRole("button", { name: "Baixar Markdown" }));
    expect(downloadFile).toHaveBeenCalledTimes(1);
    const [name, content, type] = downloadFile.mock.calls[0];
    expect(name).toBe("comparacao-octo-vs-other.md");
    expect(type).toBe("text/markdown");
    expect(content).toContain("# Comparação de perfis: @octo × @other");
    expect(content).toContain("| Seguidores | **10** | 4 |");
  });
});
