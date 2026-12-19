import RepositoryCard from "../components/RepositoryCard";

export default function Favorites({ favorites, onToggle, guestHint }) {
  return (
    <div className="stack">
      <h2>Meus favoritos ({favorites.length})</h2>
      {guestHint && (
        <p className="muted">
          Entre na sua conta para manter seus favoritos salvos em qualquer dispositivo.
        </p>
      )}
      {favorites.length === 0 ? (
        <p className="muted glass card">Você ainda não favoritou nenhum projeto. Abra a aba Repos e clique na estrela.</p>
      ) : (
        <div className="grid-cards">
          {favorites.map((r) => <RepositoryCard key={r.id} repo={r} isFavorite onToggle={onToggle} />)}
        </div>
      )}
    </div>
  );
}
