import { BarChart3, BriefcaseBusiness, LayoutDashboard, LogOut, UserRound } from "lucide-react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthProvider";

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

  return (
    <div className="min-h-screen bg-[#0A0A0A] text-white">
      <aside className="fixed inset-y-0 left-0 hidden w-64 flex-col border-r border-[#222222] bg-[#0A0A0A] px-5 py-6 md:flex">
        <Link to="/dashboard" className="rounded-xl border border-[#222222] bg-[#111111] px-4 py-4">
          <p className="text-xs uppercase tracking-[0.18em] text-white/45">LinkedIn Automation</p>
          <h1 className="mt-2 text-lg font-semibold text-white">Job Tracker OS</h1>
        </Link>

        <nav className="mt-8 flex flex-1 flex-col gap-2">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-medium transition ${
                  isActive
                    ? "border border-white bg-white text-black"
                    : "border border-transparent text-white/72 hover:border-[#222222] hover:bg-[#111111]"
                }`
              }
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="rounded-xl border border-[#222222] bg-[#111111] p-4">
          <p className="text-xs uppercase tracking-[0.18em] text-white/45">Signed in</p>
          <p className="mt-2 text-sm font-medium text-white">{user?.name}</p>
          <p className="mt-1 text-xs text-white/50">{user?.email}</p>
          <button type="button" onClick={logout} className="button-secondary mt-4 w-full">
            <LogOut size={16} />
            Logout
          </button>
        </div>
      </aside>

      <div className="md:pl-64">
        <header className="sticky top-0 z-40 border-b border-[#222222] bg-[#0A0A0A]/96 px-4 py-4 backdrop-blur md:px-8">
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div>
              <p className="text-xs uppercase tracking-[0.18em] text-white/45">Workspace</p>
              <h2 className="mt-1 text-2xl font-semibold text-white">
                {titles[location.pathname] || "Automation"}
              </h2>
            </div>

            <div className="flex gap-2 overflow-x-auto md:hidden">
              {navItems.map(({ to, label }) => (
                <NavLink
                  key={to}
                  to={to}
                  className={({ isActive }) =>
                    `whitespace-nowrap rounded-xl border px-4 py-2 text-sm font-medium ${
                      isActive
                        ? "border-white bg-white text-black"
                        : "border-[#222222] bg-[#111111] text-white/72"
                    }`
                  }
                >
                  {label}
                </NavLink>
              ))}
            </div>

            <div className="hidden items-center gap-3 md:flex">
              <div className="rounded-xl border border-[#222222] bg-[#111111] px-4 py-3">
                <p className="text-xs uppercase tracking-[0.16em] text-white/40">Account</p>
                <p className="mt-1 text-sm text-white">{user?.name}</p>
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
