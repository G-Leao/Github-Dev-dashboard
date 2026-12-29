import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { Privacy, Terms } from "../pages/Legal";
import { LEGAL_VERSION } from "../utils/legal";

describe("páginas legais", () => {
  it("privacidade explica conta, dados públicos, IA, retenção e direitos", () => {
    render(
      <MemoryRouter>
        <Privacy />
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: "Política de Privacidade" })).toBeInTheDocument();
    expect(screen.getByText(new RegExp(LEGAL_VERSION))).toBeInTheDocument();
    expect(screen.getAllByText(/hash Argon2/).length).toBeGreaterThan(0);
    expect(screen.getByText(/snapshots diários/)).toBeInTheDocument();
    expect(screen.getAllByText(/Google Gemini/).length).toBeGreaterThan(0);
    expect(screen.getByText(/permanecer desvinculada da conta até a retenção de 90 dias/)).toBeInTheDocument();
    expect(screen.getAllByText(/Dev\.g\.leao@gmail\.com/).length).toBeGreaterThan(0);
    expect(screen.getByRole("link", { name: "Termos de Uso" })).toHaveAttribute("href", "/termos");
  });

  it("termos explica gratuidade, uso proibido, limites e não afiliação", () => {
    render(
      <MemoryRouter>
        <Terms />
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: "Termos de Uso" })).toBeInTheDocument();
    expect(screen.getByText(/Hoje o Dev Dash é gratuito/)).toBeInTheDocument();
    expect(screen.getByText(/Contornar limite de requisições/)).toBeInTheDocument();
    expect(screen.getByText(/não é afiliado/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Política de Privacidade" })).toHaveAttribute("href", "/privacidade");
  });
});
