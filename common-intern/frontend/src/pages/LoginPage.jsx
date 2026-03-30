import { Link, useNavigate } from "react-router-dom";
import { useState } from "react";
import { useAuth } from "../auth/AuthProvider";
import LoadingSpinner from "../components/LoadingSpinner";

export default function LoginPage() {
  const navigate = useNavigate();
  const { login } = useAuth();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleChange = (event) => {
    setForm({ ...form, [event.target.name]: event.target.value });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError("");

    try {
      await login(form);
      navigate("/dashboard");
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "Login failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="app-shell flex min-h-screen items-center justify-center px-4 py-10">
      <div className="surface-card grid w-full max-w-5xl overflow-hidden lg:grid-cols-[1.05fr_0.95fr]">
        <section className="surface-muted border-b border-[color:var(--border)] p-10 lg:border-b-0 lg:border-r">
          <p className="section-label">LinkedIn Job Automation</p>
          <h1 className="mt-6 text-4xl font-semibold leading-tight text-primary">
            Track internships and applications from one calm workspace.
          </h1>
          <p className="mt-4 max-w-lg text-base leading-7 text-secondary">
            Scrape jobs in the background, queue Easy Apply tasks, review logs, and keep your pipeline organized without leaving the app.
          </p>
        </section>

        <section className="p-8 sm:p-10">
          <p className="section-label">Login</p>
          <h2 className="mt-3 text-3xl font-semibold text-primary">Welcome back</h2>
          <p className="mt-2 text-sm text-secondary">Use your account to reopen the automation workspace.</p>

          <form onSubmit={handleSubmit} className="mt-8 space-y-4">
            <label className="block">
              <span className="mb-2 block text-sm font-medium text-primary">Email</span>
              <input
                name="email"
                type="email"
                value={form.email}
                onChange={handleChange}
                className="input-shell"
                placeholder="you@example.com"
              />
            </label>

            <label className="block">
              <span className="mb-2 block text-sm font-medium text-primary">Password</span>
              <input
                name="password"
                type="password"
                value={form.password}
                onChange={handleChange}
                className="input-shell"
                placeholder="••••••••"
              />
            </label>

            {error ? <p className="text-sm text-red-400">{error}</p> : null}

            <button type="submit" disabled={submitting} className="button-primary w-full">
              {submitting ? <LoadingSpinner label="Signing in..." /> : "Log in"}
            </button>
          </form>

          <p className="mt-6 text-sm text-secondary">
            New here?{" "}
            <Link to="/signup" className="subtle-link font-medium">
              Create an account
            </Link>
          </p>
        </section>
      </div>
    </div>
  );
}
