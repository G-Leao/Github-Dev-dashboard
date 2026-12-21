import { act, renderHook } from "@testing-library/react";
import { vi } from "vitest";
import { FavoritesProvider } from "../context/FavoritesContext";
import { AuthContext } from "../context/auth";
import { ToastProvider } from "../components/Toast";
import { useFavorites } from "../context/favorites";

const wrapper = ({ children }) => (
  <ToastProvider>
    <AuthContext.Provider value={{ user: null }}>
      <FavoritesProvider>{children}</FavoritesProvider>
    </AuthContext.Provider>
  </ToastProvider>
);
const repo = { id: 7, name: "alpha", stars: 3, forks: 1, html_url: "https://github.com/o/alpha" };

describe("favoritos (visitante)", () => {
  beforeEach(() => localStorage.clear());

  it("alterna e persiste no localStorage", async () => {
    const { result } = renderHook(() => useFavorites(), { wrapper });
    await act(() => result.current.toggle(repo));
    expect(result.current.isFavorite(7)).toBe(true);
    expect(JSON.parse(localStorage.getItem("devdash:favorites"))[0]).toMatchObject({ id: 7, stars: 3 });
    await act(() => result.current.toggle(repo));
    expect(result.current.isFavorite(7)).toBe(false);
  });

  it("lê o formato antigo (stargazers_count) sem quebrar", () => {
    localStorage.setItem("devdash:favorites", JSON.stringify([{ id: 1, name: "old", stargazers_count: 4, forks_count: 2 }]));
    const { result } = renderHook(() => useFavorites(), { wrapper });
    expect(result.current.favorites).toHaveLength(1);
    expect(result.current.isFavorite(1)).toBe(true);
  });

  it("tolera JSON corrompido", () => {
    localStorage.setItem("devdash:favorites", "{quebrado");
    vi.spyOn(console, "error").mockImplementation(() => {});
    const { result } = renderHook(() => useFavorites(), { wrapper });
    expect(result.current.favorites).toEqual([]);
  });
});
