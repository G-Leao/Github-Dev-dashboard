import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { vi } from "vitest";
import { AuthContext } from "../context/auth";
import Compare from "../pages/Compare";
import { api } from "../services/api";
import { cleanCompareInput, compareSearchParams, readCompareQuery, validateCompare } from "../utils/compare";

vi.mock("../services/api", async (orig) => {
  const real = await orig();
  return { ...real, api: { compareProfiles: vi.fn(), compareRepos: vi.fn() } };
});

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
  ...over,
});

function LocationProbe() {
  const location = useLocation();
  return <output data-testid="url">{location.pathname + location.search}</output>;
}

const renderPage = (entry = "/compare") =>
  render(
    <MemoryRouter initialEntries={[entry]}>
      <AuthContext.Provider value={{ user: null, loading: false, openLogin: vi.fn() }}>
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
