import { useRef, useState } from "react";
import { createPortal } from "react-dom";
import { activityGrid } from "../utils/formatters";

const level = (n) => (n === 0 ? 0 : n < 3 ? 1 : n < 6 ? 2 : n < 10 ? 3 : 4);

export default function ActivityChart({ events }) {
  const grid = activityGrid(events);
  const [tooltip, setTooltip] = useState(null);
  const tooltipRef = useRef(null);

  function showTooltip(event, day) {
    const rect = tooltipRef.current?.getBoundingClientRect();
    const width = rect?.width ?? 150;
    const height = rect?.height ?? 48;
    const padding = 8;

    setTooltip({
      date: day.date,
      count: day.count,
      x: Math.max(
        padding,
        Math.min(event.clientX + 12, window.innerWidth - width - padding),
      ),
      y: Math.max(
        padding,
        Math.min(event.clientY + 12, window.innerHeight - height - padding),
      ),
    });
  }

  return (
    <div className="activity-wrapper">
      <div
        className="heat"
        role="img"
        aria-label="Atividade pública dos últimos 90 dias"
      >
        {grid.map((week, i) => (
          <div key={i} className="heat-col">
            {week.map((d) => (
              <span
                key={d.date}
                className={`cell l${level(d.count)} ${
                  d.future ? "future" : ""
                }`}
                onMouseEnter={(event) => showTooltip(event, d)}
                onMouseMove={(event) => showTooltip(event, d)}
                onMouseLeave={() => setTooltip(null)}
              />
            ))}
          </div>
        ))}
      </div>

      <p className="muted small">Últimos 90 dias.</p>

      {tooltip &&
        createPortal(
          <div
            ref={tooltipRef}
            className="activity-tooltip"
            role="tooltip"
            style={{
              left: tooltip.x,
              top: tooltip.y,
            }}
          >
            <strong>
              {tooltip.count} {tooltip.count === 1 ? "commit" : "commits"}
            </strong>

            <span>{tooltip.date}</span>
          </div>,
          document.body,
        )}
    </div>
  );
}
