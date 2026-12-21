import { daysAgo, formatNumber, heatLevel, monthLabel, relativeDays, signed } from "../utils/formatters";

const NOW = new Date("2026-12-18T12:00:00Z").getTime();

describe("formatters", () => {
  it("formata números em pt-BR e aceita valores vazios", () => {
    expect(formatNumber(1234567)).toBe("1.234.567");
    expect(formatNumber(undefined)).toBe("0");
  });
  it("calcula dias e texto relativo", () => {
    expect(daysAgo("2026-12-15T12:00:00Z", NOW)).toBe(3);
    expect(daysAgo(null, NOW)).toBeNull();
    expect(relativeDays("2026-12-18T01:00:00Z", NOW)).toBe("hoje");
    expect(relativeDays("2026-12-17T01:00:00Z", NOW)).toBe("ontem");
    expect(relativeDays("2026-10-18T12:00:00Z", NOW)).toBe("há 61 dias".replace("61 dias", "2 meses"));
    expect(relativeDays(null, NOW)).toBe("sem registro");
  });
  it("sinaliza variações e rótulos de mês", () => {
    expect(signed(5)).toBe("+5");
    expect(signed(-3)).toBe("-3");
    expect(signed(0)).toBe("0");
    expect(monthLabel("2026-03")).toBe("mar/26");
  });
  it("define o nível de cor do mapa de calor", () => {
    expect([0, 1, 3, 6, 10].map(heatLevel)).toEqual([0, 1, 2, 3, 4]);
  });
});
