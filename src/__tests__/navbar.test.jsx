import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import Navbar from "../components/Navbar";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cwd } from "node:process";

vi.mock("../services/api", () => ({
  useGithubRate: () => ({ remaining: 42, limit: 60 }),
}));

function renderNavbar(path = "/u/G-Leao") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Navbar login="G-Leao" />
    </MemoryRouter>,
  );
}

describe("navbar do app", () => {
  beforeEach(() => localStorage.clear());

  it("mostra os destinos principais e o botão Mais", () => {
    renderNavbar();
    for (const label of ["Visão geral", "Repos", "Opinião IA"]) {
      expect(screen.getByRole("link", { name: label })).toBeInTheDocument();
    }
    expect(screen.getByRole("button", { name: /mais/i })).toBeInTheDocument();
  });

  it("abre a folha com as demais funcionalidades e fecha no botão", async () => {
    const user = userEvent.setup();
    renderNavbar();
    await user.click(screen.getByRole("button", { name: /mais/i }));
    expect(screen.getByRole("dialog", { name: /mais funcionalidades/i })).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Metas" }).length).toBeGreaterThan(0);
    expect(screen.getAllByRole("link", { name: "Análise" }).length).toBeGreaterThan(1);
    expect(screen.getAllByRole("link", { name: "Comparar" }).length).toBeGreaterThan(1);
    await user.click(screen.getByRole("button", { name: /fechar menu/i }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("não esconde os nomes dos itens no celular", () => {
    const appCss = readFileSync(resolve(cwd(), "src/styles/app.css"), "utf8");
    const baseCss = readFileSync(resolve(cwd(), "src/styles/base.css"), "utf8");
    expect(baseCss).not.toMatch(/\.nav-item span:last-child\s*{\s*display:\s*none/);
    expect(appCss).toContain(".navbar .nav-item > .nav-label");
    expect(appCss).toContain(".nav-sheet .nav-item > .nav-label");
  });

  it("marca a rota atual como ativa", () => {
    renderNavbar("/u/G-Leao/repos");
    expect(screen.getByRole("link", { name: "Repos" })).toHaveClass("active");
  });
});
