import { Link, NavLink, Outlet } from "react-router-dom";

const NAV_ITEMS = [
  { to: "/valuate", label: "Valuate" },
  { to: "/retrieve", label: "Retrieval" },
  { to: "/batch", label: "Batch" },
  { to: "/health", label: "Health" },
  { to: "/metrics", label: "Metrics" },
];

export default function AppShell() {
  return (
    <div className="app-shell">
      <aside className="side-nav glass-card">
        <div className="brand-block">
          <Link to="/valuate" className="brand-link">
            <span className="brand-mark" aria-hidden="true" />
            <div>
              <h1>FinCorp</h1>
              <p>Collateral Intelligence</p>
            </div>
          </Link>
        </div>

        <nav className="nav-list" aria-label="Main navigation">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                isActive ? "nav-item nav-item-active" : "nav-item"
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <main className="main-panel">
        <Outlet />
      </main>
    </div>
  );
}
