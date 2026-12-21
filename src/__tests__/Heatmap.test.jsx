import { fireEvent, render, screen } from "@testing-library/react";
import Heatmap from "../components/Heatmap";

const grid = Array.from({ length: 2 }, (_, w) =>
  Array.from({ length: 7 }, (_, d) => ({ date: `2026-12-${String(1 + w * 7 + d).padStart(2, "0")}`, count: d, future: w === 1 && d > 2 })));

describe("Heatmap acessível", () => {
  it("expõe resumo em texto e navegação por setas", () => {
    render(<Heatmap grid={grid} unit="eventos" label="Teste" monthly={[{ month: "2026-12", count: 9 }]} />);
    const map = screen.getByRole("application");
    expect(map).toHaveAttribute("aria-label", expect.stringContaining("Teste:"));
    fireEvent.focus(map);
    fireEvent.keyDown(map, { key: "ArrowDown" });
    expect(screen.getAllByText(/eventos?$/i).length).toBeGreaterThan(0);
    expect(screen.getByText("Ver como tabela")).toBeInTheDocument();
  });
  it("não navega para dias futuros", () => {
    render(<Heatmap grid={grid} unit="eventos" label="Teste" />);
    const map = screen.getByRole("application");
    fireEvent.focus(map);
    for (let i = 0; i < 8; i++) fireEvent.keyDown(map, { key: "ArrowDown" });
    expect(document.querySelectorAll(".cell.focus.future")).toHaveLength(0);
  });
});
