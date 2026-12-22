import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { ToastProvider } from "../components/Toast";
import { AuthContext } from "../context/auth";
import Goals from "../pages/Goals";
import { api } from "../services/api";
import { describeNeed, groupAchievements, levelPct, statusOf } from "../utils/goals";

vi.mock("../services/api", async (orig) => {
  const real = await orig();
  return { ...real, api: { goals: vi.fn(), createGoal: vi.fn(), updateGoal: vi.fn(), deleteGoal: vi.fn() } };
});

const goal = (over = {}) => ({
  id: 1, login: "octo", metric: "commits", label: "Commits", unit: "commits", period: "week", target: 20,
  title: "20 commits por semana", basis: null,
  progress: {
    current: 8, target: 20, pct: 40, status: "behind", hits: 1, period_streak: 1, xp: 40,
    period: { kind: "week", start: "2026-12-21", end: "2026-12-27", days_left: 4, needed_per_day: 2.4 },
    history: [{ start: "2026-12-14", value: 25, hit: true }, { start: "2026-12-07", value: 3, hit: false }],
  },
  ...over,
});
const payload = (goals = [goal()]) => ({
  goals,
  achievements: [
    { id: "a", title: "Cem estrelas", description: "x", earned: false, current: 3, target: 100, xp: 50, login: "octo" },
    { id: "b", title: "Uma semana seguida", description: "y", earned: true, current: 7, target: 7, xp: 50, login: "octo" },
  ],
  summary: { xp: 90, level: 1, level_xp: 90, level_span: 100, next_level_at: 100, goal_xp: 40, achievement_xp: 50, stale: false },
  catalog: [
    { metric: "commits", label: "Commits", unit: "commits", periods: ["week", "month"], hint: "h1" },
    { metric: "stars", label: "Estrelas", unit: "estrelas", periods: [null], hint: "h2" },
  ],
  limit: 12,
});

const renderPage = (user = { id: 1, preferences: {} }) =>
  render(
    <MemoryRouter>
      <ToastProvider>
        <AuthContext.Provider value={{ user, openLogin: vi.fn() }}>
          <Goals />
        </AuthContext.Provider>
      </ToastProvider>
    </MemoryRouter>,
  );

describe("utils de metas", () => {
  it("descreve o que falta", () => {
    expect(describeNeed(goal())).toBe("Faltam 12 commits em 5 dias (cerca de 2,4 por dia).");
    expect(describeNeed(goal({ progress: { ...goal().progress, status: "done" } }))).toBe("Meta batida neste período.");
    const total = goal({ period: null, progress: { current: 3, target: 10, status: "open", period: null } });
    expect(describeNeed(total)).toBe("Faltam 7 commits.");
  });
  it("rótulos, grupos e nível", () => {
    expect(statusOf({ status: "on_track" }).label).toBe("No ritmo");
    const g = groupAchievements(payload().achievements);
    expect(g[0].earned).toBe(1);
    expect(g[0].items[0].id).toBe("b"); // conquistadas primeiro
    expect(levelPct({ level_xp: 25, level_span: 100 })).toBe(25);
  });
});

describe("página de metas", () => {
  beforeEach(() => vi.clearAllMocks());

  it("pede login para visitantes", () => {
    renderPage(null);
    expect(screen.getByText(/ficam salvos na sua conta/i)).toBeInTheDocument();
    expect(api.goals).not.toHaveBeenCalled();
  });

  it("mostra nível, meta, histórico e conquistas", async () => {
    api.goals.mockResolvedValue(payload());
    renderPage();
    expect(await screen.findByText("20 commits por semana")).toBeInTheDocument();
    expect(screen.getByText("90 XP")).toBeInTheDocument();
    expect(screen.getByText("Atrasada")).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "20 commits por semana" })).toHaveAttribute("aria-valuenow", "40");
    expect(screen.getByText("1 período seguido")).toBeInTheDocument();
    expect(screen.getByText("Uma semana seguida")).toBeInTheDocument();
    expect(screen.getByText("Conquistada · +50 XP")).toBeInTheDocument();
  });

  it("cria uma meta com os valores do formulário", async () => {
    api.goals.mockResolvedValue(payload([]));
    api.createGoal.mockResolvedValue({ goal: goal() });
    renderPage({ id: 1, preferences: { default_login: "octo" } });
    await screen.findByText(/Nenhuma meta ainda/);
    await userEvent.clear(screen.getByLabelText(/Alvo/));
    await userEvent.type(screen.getByLabelText(/Alvo/), "15");
    await userEvent.click(screen.getByRole("button", { name: "Criar meta" }));
    await waitFor(() =>
      expect(api.createGoal).toHaveBeenCalledWith({ login: "octo", metric: "commits", period: "week", target: 15, title: null }),
    );
    expect(api.goals).toHaveBeenCalledTimes(2); // recarrega depois de criar
  });

  it("some o período em metas totais e remove uma meta", async () => {
    api.goals.mockResolvedValue(payload());
    api.deleteGoal.mockResolvedValue({ ok: true });
    renderPage({ id: 1, preferences: { default_login: "octo" } });
    await screen.findByText("20 commits por semana");
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "stars");
    expect(screen.queryByLabelText("Período")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remover" }));
    await waitFor(() => expect(api.deleteGoal).toHaveBeenCalledWith(1));
  });
});
