import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import AuthModal from "../components/AuthModal";

const setup = (props = {}) => {
  const p = { onClose: vi.fn(), onSignIn: vi.fn().mockResolvedValue({}), onSignUp: vi.fn().mockResolvedValue({}), ...props };
  render(<AuthModal {...p} />);
  return p;
};

describe("AuthModal", () => {
  it("entra com e-mail e senha e fecha", async () => {
    const p = setup();
    await userEvent.type(screen.getByLabelText("E-mail"), "ana@example.com");
    await userEvent.type(screen.getByLabelText("Senha"), "senha-forte-123");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
    expect(p.onSignIn).toHaveBeenCalledWith("ana@example.com", "senha-forte-123");
    expect(p.onClose).toHaveBeenCalled();
  });

  it("mostra mensagem amigável e não fecha quando a API recusa", async () => {
    const p = setup({ onSignIn: vi.fn().mockResolvedValue({ error: { code: "INVALID_CREDENTIALS" } }) });
    await userEvent.type(screen.getByLabelText("E-mail"), "ana@example.com");
    await userEvent.type(screen.getByLabelText("Senha"), "x");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("E-mail ou senha incorretos.");
    expect(p.onClose).not.toHaveBeenCalled();
  });

  it("alterna para cadastro e só mostra GitHub quando configurado", async () => {
    const p = setup();
    expect(screen.queryByText("Continuar com GitHub")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Criar uma conta" }));
    await userEvent.type(screen.getByLabelText("E-mail"), "novo@example.com");
    await userEvent.type(screen.getByLabelText("Senha"), "senha-forte-123");
    await userEvent.click(screen.getByLabelText(/Li e aceito/));
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar" }));
    expect(p.onSignUp).toHaveBeenCalledWith("novo@example.com", "senha-forte-123", true);
  });

  it("exige o aceite e mostra os links legais no cadastro e no login", async () => {
    const p = setup();
    expect(screen.getByRole("link", { name: "Política de Privacidade" })).toHaveAttribute("href", "/privacidade");
    expect(screen.getByRole("link", { name: "Termos de Uso" })).toHaveAttribute("href", "/termos");
    await userEvent.click(screen.getByRole("button", { name: "Criar uma conta" }));
    expect(screen.getByRole("link", { name: "Política de Privacidade" })).toHaveAttribute("href", "/privacidade");
    expect(screen.getByRole("link", { name: "Termos de Uso" })).toHaveAttribute("href", "/termos");
    const checkbox = screen.getByLabelText(/Li e aceito/);
    expect(checkbox).toBeRequired();
    expect(checkbox).not.toBeChecked();
    await userEvent.type(screen.getByLabelText("E-mail"), "novo@example.com");
    await userEvent.type(screen.getByLabelText("Senha"), "senha-forte-123");
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar" }));
    expect(p.onSignUp).not.toHaveBeenCalled();
  });

  it("exibe o botão do GitHub quando o servidor o habilita", () => {
    setup({ githubEnabled: true });
    expect(screen.getByText("Continuar com GitHub")).toHaveAttribute("href", "/api/v1/auth/github");
  });
});
