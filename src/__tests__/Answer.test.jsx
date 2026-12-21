import { render, screen } from "@testing-library/react";
import Answer from "../components/Answer";

describe("Answer (markdown simples)", () => {
  it("renderiza negrito, listas e código", () => {
    const { container } = render(<Answer text={"**Pontos fortes**\n- um\n- dois\n\n`x = 1`"} />);
    expect(container.querySelector("strong")).toHaveTextContent("Pontos fortes");
    expect(container.querySelectorAll("li")).toHaveLength(2);
    expect(container.querySelector("code")).toHaveTextContent("x = 1");
  });
  it("não cria HTML a partir do texto e só aceita links http(s)", () => {
    const { container } = render(<Answer text={'<img src=x onerror=alert(1)> [ok](https://a.com) [mau](javascript:alert(1))'} />);
    expect(container.querySelector("img")).toBeNull();
    const links = container.querySelectorAll("a");
    expect(links).toHaveLength(1);
    expect(links[0]).toHaveAttribute("href", "https://a.com");
    expect(screen.getByText(/onerror/)).toBeInTheDocument();
  });
});
