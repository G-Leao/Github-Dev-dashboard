import { useState } from "react";
import RepositoryCard from "../components/RepositoryCard";
import { useFavorites } from "../context/favorites";
import { useAuth } from "../context/auth";
import { useToast } from "../context/toast";

export default function Favorites() {
  const { favorites, toggle, importLocal, localCount } = useFavorites();
  const { user } = useAuth();
  const toast = useToast();
  const [busy, setBusy] = useState(false);

  async function doImport() {
    setBusy(true);
    try {
      const r = await importLocal();
      toast(`${r.imported} favorito(s) importado(s)${r.skipped ? `, ${r.skipped} ignorado(s)` : ""}.`, "success");
    } catch (e) {
      toast(e.message || "Falha ao importar.", "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      <h2>Meus favoritos ({favorites.length})</h2>
      {!user && <p className="notice">Visitante: os favoritos ficam só neste navegador. Entre com o GitHub para guardá-los na conta.</p>}
      {user && localCount > 0 && (
        <div className="notice">
          Há {localCount} favorito(s) salvo(s) neste navegador.{" "}
          <button className="btn ghost" disabled={busy} onClick={doImport}>Importar para a conta</button>
        </div>
      )}
      {favorites.length === 0 ? (
        <p className="muted glass card">Você ainda não favoritou nenhum projeto. Abra a aba Repos e clique na estrela.</p>
      ) : (
        <div className="grid-cards">
          {favorites.map((r) => <RepositoryCard key={r.id} repo={r} isFavorite onToggle={toggle} />)}
        </div>
      )}
    </div>
  );
}
