const Svg = ({ children }) => (
  <svg
    width="20"
    height="20"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    {children}
  </svg>
);

const ICONS = {
  overview: (
    <Svg>
      <rect x="3" y="3" width="7" height="9" rx="1.5" />
      <rect x="14" y="3" width="7" height="5" rx="1.5" />
      <rect x="14" y="12" width="7" height="9" rx="1.5" />
      <rect x="3" y="16" width="7" height="5" rx="1.5" />
    </Svg>
  ),
  repos: (
    <Svg>
      <circle cx="6" cy="6" r="2.5" />
      <circle cx="6" cy="18" r="2.5" />
      <circle cx="18" cy="9" r="2.5" />
      <path d="M6 8.5v7" />
      <path d="M18 11.5c0 3-3 3.5-8 4.5" />
    </Svg>
  ),
  analytics: (
    <Svg>
      <path d="M3 3v18h18" />
      <path d="M7 15l4-4 3 3 5-6" />
    </Svg>
  ),
  ai: (
    <Svg>
      <path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z" />
      <path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z" />
    </Svg>
  ),
  favorites: (
    <Svg>
      <path d="M12 3.5l2.7 5.5 6 .9-4.4 4.2 1 6-5.3-2.8-5.3 2.8 1-6L3.3 9.9l6-.9z" />
    </Svg>
  ),
};

const ITEMS = [
  ["overview", "Overview"],
  ["repos", "Repos"],
  ["analytics", "Analytics"],
  ["ai", "AI Opinion"],
  ["favorites", "Favoritos"],
];

export default function Sidebar({ page, onChange }) {
  const foundIndex = ITEMS.findIndex(([id]) => id === page);
  const activeIndex = Math.max(0, foundIndex);

  return (
    <nav className="sidebar glass" aria-label="Navegação principal">
      <div className="brand">
        <span className="brand-mark" aria-hidden="true">
          &lt;/&gt;
        </span>
        <span>
          Dev Dash<small>GITHUB INTELLIGENCE</small>
        </span>
      </div>

      <div
        className={`nav-list${foundIndex < 0 ? " no-active" : ""}`}
        style={{ "--active": activeIndex }}
      >
        <span className="nav-caption">Workspace</span>
        <span className="nav-indicator" aria-hidden="true" />
        {ITEMS.map(([id, label]) => (
          <button
            key={id}
            className={`nav-item ${page === id ? "active" : ""}`}
            aria-current={page === id ? "page" : undefined}
            aria-label={label}
            title={label}
            onClick={() => onChange(id)}
          >
            <span className="nav-icon">{ICONS[id]}</span>
            <span className="nav-label">{label}</span>
          </button>
        ))}
      </div>

      <div className="sidebar-footer">
        <span className="status-dot" /> API status: public
      </div>
    </nav>
  );
}
