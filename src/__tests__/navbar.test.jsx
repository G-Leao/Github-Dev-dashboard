import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import Navbar from "../components/Navbar";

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
    for (const label of ["Visão geral", "Repos", "Análise", "Opinião IA", "Comparar"]) {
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
    await user.click(screen.getByRole("button", { name: /fechar menu/i }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("marca a rota atual como ativa", () => {
    renderNavbar("/compare");
    expect(screen.getByRole("link", { name: "Comparar" })).toHaveClass("active");
  });
});
