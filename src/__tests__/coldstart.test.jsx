import { act, render, screen } from "@testing-library/react";
import { MemoryRouter, Outlet, Route, Routes } from "react-router-dom";
import { vi } from "vitest";
import { AuthContext } from "../context/auth";
import WakingHint from "../components/WakingHint";
import Overview from "../pages/Overview";
import { api, request } from "../services/api";
import { loadCachedOverview, saveCachedOverview } from "../utils/profileCache";

vi.mock("../services/api", async (orig) => {
  const real = await orig();
  return { ...real, api: { overview: vi.fn(), stack: vi.fn() } };
});

const overviewData = {
  profile: {
    login: "octo",
    name: "Octo Cat",
    avatar_url: "http://a/x.png",
    html_url: "https://github.com/octo",
    bio: "Dev",
    created_at: "2020-01-01T00:00:00Z",
  },
  totals: { public_repos: 3, repos_loaded: 3, truncated: false, followers: 10, stars: 6, forks_excluded: 1 },
  repos_by_year: [],
  languages: { items: [{ name: "Python", percent: 67 }], basis: "repos" },
  meta: { stale: false },
};

describe("cache da última versão do perfil", () => {
  beforeEach(() => localStorage.clear());

  it("salva, lê de volta e expira depois de 7 dias", () => {
    const now = Date.now();
    saveCachedOverview("Octo", false, overviewData, now);
    expect(loadCachedOverview("octo", false, now + 1000)?.data.profile.login).toBe("octo");
    expect(loadCachedOverview("octo", true, now)).toBeNull(); // forks é outra versão
    expect(loadCachedOverview("octo", false, now + 8 * 24 * 3600 * 1000)).toBeNull();
  });

  it("ignora conteúdo corrompido ou de outro formato", () => {
    localStorage.setItem("devdash:overview:octo:own", "{quebrado");
    expect(loadCachedOverview("octo", false)).toBeNull();
    localStorage.setItem("devdash:overview:octo:own", JSON.stringify({ data: { foo: 1 }, savedAt: Date.now() }));
    expect(loadCachedOverview("octo", false)).toBeNull();
  });
});

describe("aviso de servidor acordando", () => {
  it("só aparece depois da espera longa", () => {
    vi.useFakeTimers();
    try {
      render(<WakingHint delayMs={4000} />);
      expect(screen.queryByText(/servidor gratuito pode levar/)).not.toBeInTheDocument();
      act(() => vi.advanceTimersByTime(4000));
      expect(screen.getByText(/servidor gratuito pode levar até cerca de um minuto para acordar/)).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("retry de leitura no cold start", () => {
  afterEach(() => vi.restoreAllMocks());

  it("GET repete após falha de rede e 503, até responder", async () => {
    vi.useFakeTimers();
    try {
      const fetchMock = vi
        .fn()
        .mockRejectedValueOnce(new TypeError("network"))
        .mockResolvedValueOnce({ ok: false, status: 503, json: async () => ({ error: { code: "X" } }) })
        .mockResolvedValueOnce({ ok: true, status: 200, json: async () => ({ hello: "world" }) });
      vi.stubGlobal("fetch", fetchMock);
      const promise = request("/profiles/octo/overview");
      await act(async () => vi.advanceTimersByTimeAsync(1500));
      await act(async () => vi.advanceTimersByTimeAsync(4000));
      await expect(promise).resolves.toEqual({ hello: "world" });
      expect(fetchMock).toHaveBeenCalledTimes(3);
    } finally {
      vi.useRealTimers();
      vi.unstubAllGlobals();
    }
  });

  it("escrita (POST) nunca repete sozinha", async () => {
    const fetchMock = vi.fn().mockRejectedValue(new TypeError("network"));
    vi.stubGlobal("fetch", fetchMock);
    await expect(request("/auth/login", { method: "POST", body: {} })).rejects.toMatchObject({ code: "NETWORK" });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    vi.unstubAllGlobals();
  });
});

describe("Overview com última versão salva", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    api.stack.mockResolvedValue({ frameworks: [], tools: [], note: "", analyzed_repos: 0, total_repos: 0 });
  });

  const renderOverview = () =>
    render(
      <MemoryRouter initialEntries={["/u/octo"]}>
        <AuthContext.Provider value={{ user: null, loading: false }}>
          <Routes>
            <Route path="/u/:login" element={<Outlet context={{ login: "octo" }} />}>
              <Route index element={<Overview />} />
            </Route>
          </Routes>
        </AuthContext.Provider>
      </MemoryRouter>,
    );

  it("mostra a versão salva com aviso enquanto a API acorda", async () => {
    saveCachedOverview("octo", false, overviewData);
    api.overview.mockReturnValue(new Promise(() => {})); // API ainda acordando
    renderOverview();
    expect(await screen.findByText("Octo Cat")).toBeInTheDocument();
    expect(screen.getByText(/última versão salva neste navegador/)).toBeInTheDocument();
    expect(screen.getByText(/enquanto atualiza/)).toBeInTheDocument();
  });

  it("se a atualização falha, mantém a versão salva e oferece tentar de novo", async () => {
    saveCachedOverview("octo", false, overviewData);
    api.overview.mockRejectedValue(Object.assign(new Error("sem rede"), { code: "NETWORK" }));
    renderOverview();
    expect(await screen.findByText(/Não foi possível atualizar agora/)).toBeInTheDocument();
    expect(screen.getByText("Octo Cat")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Tentar novamente" })).toBeInTheDocument();
  });

  it("resposta nova substitui a salva e renova o cache", async () => {
    saveCachedOverview("octo", false, overviewData);
    const fresh = { ...overviewData, totals: { ...overviewData.totals, followers: 99 } };
    api.overview.mockResolvedValue(fresh);
    renderOverview();
    expect(await screen.findByText("99")).toBeInTheDocument();
    expect(screen.queryByText(/última versão salva/)).not.toBeInTheDocument();
    expect(loadCachedOverview("octo", false)?.data.totals.followers).toBe(99);
  });
});
