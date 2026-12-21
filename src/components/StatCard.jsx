export default function StatCard({ icon, value, label, detail = "dados do perfil" }) {
  return (
    <div className="stat glass">
      <div className="stat-heading">
        <span className="muted">{label}</span>
        <span className="stat-icon" aria-hidden="true">{icon}</span>
      </div>
      <strong>{value}</strong>
      <span className="stat-detail">{detail}</span>
    </div>
  );
}
