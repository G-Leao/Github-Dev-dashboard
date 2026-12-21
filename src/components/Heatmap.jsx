import { useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { formatDay, heatLevel, monthLabel } from "../utils/formatters";

/** Mapa de calor acessível: navegação por setas, resumo em texto e tabela mensal alternativa. */
export default function Heatmap({ grid, unit = "eventos", label, monthly }) {
  const [active, setActive] = useState(null); // [semana, dia]
  const [tip, setTip] = useState(null);
  const ref = useRef(null);

  const total = useMemo(() => grid.flat().reduce((s, d) => s + d.count, 0), [grid]);
  const days = grid.flat().filter((d) => !d.future);
  const summary = `${label}: ${total} ${unit} em ${days.length} dias, ${days.filter((d) => d.count > 0).length} com atividade.`;
  const cur = active ? grid[active[0]]?.[active[1]] : null;

  function onKey(e) {
    const [w, d] = active || [grid.length - 1, 0];
    const move = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[e.key];
    if (!move) return;
    e.preventDefault();
    const nw = Math.min(grid.length - 1, Math.max(0, w + move[0]));
    const nd = Math.min(6, Math.max(0, d + move[1]));
    if (!grid[nw][nd].future) setActive([nw, nd]);
  }

  return (
    <div className="activity-wrapper">
      <div ref={ref} className="heat" role="application" tabIndex={0} aria-label={`${summary} Use as setas para explorar os dias.`}
        onKeyDown={onKey} onFocus={() => !active && setActive([grid.length - 1, 0])} onBlur={() => setActive(null)}>
        {grid.map((week, w) => (
          <div key={w} className="heat-col" aria-hidden="true">
            {week.map((d, i) => (
              <span key={d.date}
                className={`cell l${heatLevel(d.count)} ${d.future ? "future" : ""} ${active?.[0] === w && active?.[1] === i ? "focus" : ""}`}
                onMouseEnter={(e) => setTip({ ...d, x: e.clientX + 12, y: e.clientY + 12 })}
                onMouseMove={(e) => setTip({ ...d, x: e.clientX + 12, y: e.clientY + 12 })}
                onMouseLeave={() => setTip(null)} />
            ))}
          </div>
        ))}
      </div>
      <p className="visually-hidden" aria-live="polite">{cur ? `${formatDay(cur.date)}: ${cur.count} ${unit}` : ""}</p>
      {cur && <p className="muted small">{formatDay(cur.date)}: {cur.count} {unit}</p>}
      {tip && createPortal(
        <div className="activity-tooltip" role="tooltip" style={{ left: Math.min(tip.x, window.innerWidth - 170), top: tip.y }}>
          <strong>{tip.count} {tip.count === 1 ? unit.replace(/s$/, "") : unit}</strong>
          <span>{formatDay(tip.date)}</span>
        </div>, document.body)}
      {monthly?.length > 0 && (
        <details className="alt-table">
          <summary>Ver como tabela</summary>
          <table>
            <thead><tr><th scope="col">Mês</th><th scope="col">Total</th></tr></thead>
            <tbody>{monthly.map((m) => <tr key={m.month}><th scope="row">{monthLabel(m.month)}</th><td>{m.count}</td></tr>)}</tbody>
          </table>
        </details>
      )}
    </div>
  );
}
