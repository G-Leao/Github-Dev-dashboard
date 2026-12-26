/**
 * Resumo determinístico da comparação, calculado no servidor a partir dos
 * números da tabela (Fase 3). É o fallback honesto quando a IA está
 * indisponível: rotulado como "sem IA", nunca finge ser opinião do modelo.
 */
export default function CompareSummary({ summary, heading = "Resumo dos números (sem IA)" }) {
  if (!summary?.lines?.length) return null;
  return (
    <section className="glass card compare-summary" aria-label={heading}>
      <h3>{heading}</h3>
      <ul>
        {summary.lines.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      {summary.note && <p className="muted small">{summary.note}</p>}
    </section>
  );
}
