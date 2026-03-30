import { BarChart3, BriefcaseBusiness, LayoutDashboard, LogOut, Moon, Sun, UserRound } from "lucide-react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthProvider";
import { useTheme } from "./ThemeProvider";

const navItems = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/jobs", label: "Jobs", icon: BriefcaseBusiness },
  { to: "/tracking", label: "Tracking", icon: BarChart3 },
  { to: "/profile", label: "Profile", icon: UserRound }
];

const titles = {
  "/dashboard": "Dashboard",
  "/jobs": "Jobs",
  "/tracking": "Tracking",
  "/profile": "Profile"
};

export default function Layout({ children }) {
  const location = useLocation();
  const { user, logout } = useAuth();
  const { isDark, toggleTheme } = useTheme();

  return (
    <div className="app-shell min-h-screen">
      <aside className="fixed inset-y-0 left-0 hidden w-64 flex-col border-r border-[color:var(--border)] bg-[color:var(--bg)] px-5 py-6 md:flex">
        <Link to="/dashboard" className="surface-card px-4 py-4">
          <p className="section-label">LinkedIn Job Automation</p>
          <h1 className="mt-2 text-lg font-semibold text-primary">Job Tracker OS</h1>
        </Link>

        <nav className="mt-8 flex flex-1 flex-col gap-2">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-medium transition ${
                  isActive
                    ? "border border-[color:var(--text-primary)] bg-[color:var(--text-primary)] text-[color:var(--bg)]"
                    : "border border-transparent text-secondary hover:border-[color:var(--border)] hover:bg-[color:var(--card)]"
                }`
              }
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="surface-card p-4">
          <p className="section-label">Signed in</p>
          <p className="mt-2 text-sm font-medium text-primary">{user?.name}</p>
          <p className="mt-1 text-xs text-secondary">{user?.email}</p>
          <button type="button" onClick={logout} className="button-secondary mt-4 w-full">
            <LogOut size={16} />
            Logout
          </button>
        </div>
      </aside>

      <div className="md:pl-64">
        <header className="sticky top-0 z-40 border-b border-[color:var(--border)] bg-[color:var(--bg)]/96 px-4 py-4 backdrop-blur md:px-8">
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div>
              <p className="section-label">Workspace</p>
              <h2 className="mt-1 text-2xl font-semibold text-primary">
                {titles[location.pathname] || "Automation"}
              </h2>
            </div>

            <div className="flex flex-wrap gap-2 overflow-x-auto md:hidden">
              <button type="button" onClick={toggleTheme} className="button-secondary">
                {isDark ? <Sun size={16} /> : <Moon size={16} />}
                {isDark ? "Light" : "Dark"}
              </button>
              {navItems.map(({ to, label }) => (
                <NavLink
                  key={to}
                  to={to}
                  className={({ isActive }) =>
                    `whitespace-nowrap rounded-xl border px-4 py-2 text-sm font-medium ${
                      isActive
                        ? "border-[color:var(--text-primary)] bg-[color:var(--text-primary)] text-[color:var(--bg)]"
                        : "border-[color:var(--border)] bg-[color:var(--card)] text-secondary"
                    }`
                  }
                >
                  {label}
                </NavLink>
              ))}
            </div>

            <div className="hidden items-center gap-3 md:flex">
              <button type="button" onClick={toggleTheme} className="button-secondary">
                {isDark ? <Sun size={16} /> : <Moon size={16} />}
                {isDark ? "Light mode" : "Dark mode"}
              </button>
              <div className="surface-card px-4 py-3">
                <p className="section-label">Account</p>
                <p className="mt-1 text-sm text-primary">{user?.name}</p>
              </div>
              <button type="button" onClick={logout} className="button-secondary">
                <LogOut size={16} />
                Logout
              </button>
            </div>
          </div>
        </header>

        <main className="px-4 py-6 md:px-8 md:py-8">{children}</main>
      </div>
    </div>
  );
}
