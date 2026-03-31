import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, ShieldCheck } from "lucide-react";
import { useMemo, useState } from "react";
import { useAuth } from "../auth/AuthProvider";
import AuthField from "../components/AuthField";
import LoadingSpinner from "../components/LoadingSpinner";

function validate(form) {
  const nextErrors = {};
  if (!form.email.trim()) {
    nextErrors.email = "Email is required.";
  }
  if (!form.password.trim()) {
    nextErrors.password = "Password is required.";
  }
  return nextErrors;
}

export default function LoginPage() {
  const navigate = useNavigate();
  const { login } = useAuth();
  const [form, setForm] = useState({ email: "", password: "", remember_me: true });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const canSubmit = useMemo(
    () => Boolean(form.email.trim() && form.password.trim() && !submitting),
    [form.email, form.password, submitting]
  );

  const handleChange = (event) => {
    const { name, value, type, checked } = event.target;
    setForm((current) => ({
      ...current,
      [name]: type === "checkbox" ? checked : value
    }));
    setErrors((current) => ({ ...current, [name]: "" }));
    setError("");
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const validationErrors = validate(form);
    setErrors(validationErrors);
    if (Object.keys(validationErrors).length > 0) {
      return;
    }

    setSubmitting(true);
    setError("");

    try {
      await login(form);
      navigate("/dashboard");
    } catch (requestError) {
      if (!requestError.response) {
        setError("Cannot reach the backend API. Start the FastAPI server and try again.");
      } else {
        setError(requestError.response?.data?.detail || "Login failed.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="app-shell flex min-h-screen items-center justify-center px-4 py-10">
      <div className="surface-card grid w-full max-w-6xl overflow-hidden lg:grid-cols-[1.04fr_0.96fr]">
        <section className="panel-muted relative overflow-hidden border-b border-[color:var(--border)] p-10 lg:border-b-0 lg:border-r">
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_left,rgba(14,165,233,0.12),transparent_34%),radial-gradient(circle_at_bottom_right,rgba(34,197,94,0.12),transparent_30%)]" />
          <div className="relative">
            <p className="section-kicker">Automation Workspace</p>
            <h1 className="mt-6 max-w-xl text-[2rem] font-semibold leading-tight">
              Re-open your job automation system in one clean, secure workspace.
            </h1>
            <p className="body-copy mt-4 max-w-lg">
              Track public job feeds, automate eligible LinkedIn applications, resume interrupted flows,
              and keep your application history synced from the same dashboard.
            </p>

            <div className="mt-10 grid gap-4 sm:grid-cols-2">
              <div className="surface-card p-4">
                <p className="section-kicker">Scraping</p>
                <p className="mt-2 text-sm muted-text">Multi-source public job discovery with resume-based scoring.</p>
              </div>
              <div className="surface-card p-4">
                <p className="section-kicker">Tracking</p>
                <p className="mt-2 text-sm muted-text">Applications, interviews, and offers stay in one timeline.</p>
              </div>
            </div>
          </div>
          </section>

        <section className="p-8 sm:p-10">
          <p className="section-kicker">Login</p>
          <h2 className="page-title mt-3">Welcome back</h2>
          <p className="body-copy mt-2">Sign in to continue where your last automation cycle left off.</p>

          <form onSubmit={handleSubmit} className="mt-8 space-y-4">
            <AuthField
              label="Email"
              name="email"
              type="email"
              value={form.email}
              onChange={handleChange}
              autoComplete="email"
              error={errors.email}
              required
            />

            <AuthField
              label="Password"
              name="password"
              type="password"
              value={form.password}
              onChange={handleChange}
              autoComplete="current-password"
              error={errors.password}
              required
            />

            <label className="flex items-center justify-between gap-3 rounded-2xl border border-[color:var(--border)] px-4 py-3 text-sm">
              <span className="flex items-center gap-3">
                <input
                  name="remember_me"
                  type="checkbox"
                  checked={form.remember_me}
                  onChange={handleChange}
                  className="h-4 w-4 rounded border-[color:var(--border)]"
                />
                Remember me on this device
              </span>
              <ShieldCheck size={16} className="muted-icon" />
            </label>

            {error ? <p className="text-sm text-red-600">{error}</p> : null}

            <button type="submit" disabled={!canSubmit} className="button-primary w-full">
              {submitting ? <LoadingSpinner label="Signing in..." /> : <><ArrowRight size={16} /> Log in</>}
            </button>
          </form>

          <p className="mt-6 text-sm muted-text">
            New here?{" "}
            <Link to="/signup" className="font-medium underline underline-offset-4">
              Create an account
            </Link>
          </p>
        </section>
      </div>
    </div>
  );
}
