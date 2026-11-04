import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Sparkles } from "lucide-react";
import { useMemo, useState } from "react";
import { useAuth } from "../auth/AuthProvider";
import AuthField from "../components/AuthField";
import LoadingSpinner from "../components/LoadingSpinner";

const initialForm = {
  name: "",
  email: "",
  password: "",
  linkedin_email: "",
  linkedin_password: "",
  remember_me: true
};

function validate(form) {
  const nextErrors = {};
  if (!form.name.trim()) {
    nextErrors.name = "Name is required.";
  }
  if (!form.email.trim()) {
    nextErrors.email = "Email is required.";
  }
  if (form.password.length < 8) {
    nextErrors.password = "Password must be at least 8 characters.";
  }
  if (!form.linkedin_email.trim()) {
    nextErrors.linkedin_email = "LinkedIn email is required.";
  }
  if (form.linkedin_password.length < 6) {
    nextErrors.linkedin_password = "LinkedIn password must be at least 6 characters.";
  }
  return nextErrors;
}

export default function SignupPage() {
  const navigate = useNavigate();
  const { signup } = useAuth();
  const [form, setForm] = useState(initialForm);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const canSubmit = useMemo(
    () =>
      Boolean(
        form.name.trim() &&
        form.email.trim() &&
        form.password.trim() &&
        form.linkedin_email.trim() &&
        form.linkedin_password.trim() &&
        !submitting
      ),
    [form, submitting]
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
      await signup(form);
      navigate("/dashboard");
    } catch (requestError) {
      if (!requestError.response) {
        setError("Cannot reach the backend API. Start the FastAPI server and try again.");
      } else {
        setError(requestError.response?.data?.detail || "Signup failed.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="app-shell flex min-h-screen items-center justify-center px-4 py-10">
      <div className="surface-card grid w-full max-w-6xl overflow-hidden lg:grid-cols-[0.96fr_1.04fr]">
        <section className="panel-muted relative overflow-hidden border-b border-[color:var(--border)] p-10 lg:border-b-0 lg:border-r">
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_left,rgba(124,58,237,0.12),transparent_34%),radial-gradient(circle_at_bottom_right,rgba(249,115,22,0.1),transparent_30%)]" />
          <div className="relative">
            <p className="section-kicker">Create Account</p>
            <h1 className="mt-6 max-w-xl text-[2rem] font-semibold leading-tight">
              Build an automation profile that can discover, rank, and track jobs for you.
            </h1>
            <p className="body-copy mt-4 max-w-lg">
              Your account stores platform access, LinkedIn credentials, resume intelligence, and the profile
              data needed for automation-safe form filling.
            </p>

            <div className="mt-10 space-y-4">
              <div className="surface-card flex items-start gap-3 p-4">
                <Sparkles size={18} className="mt-0.5 muted-icon" />
                <p className="text-sm muted-text">Resume analysis suggests better search queries automatically.</p>
              </div>
              <div className="surface-card flex items-start gap-3 p-4">
                <Sparkles size={18} className="mt-0.5 muted-icon" />
                <p className="text-sm muted-text">Eligible LinkedIn jobs can still use the existing apply automation.</p>
              </div>
            </div>
          </div>
        </section>

        <section className="p-8 sm:p-10">
          <p className="section-kicker">Signup</p>
          <h2 className="page-title mt-3">Create your workspace</h2>
          <p className="body-copy mt-2">Set up the account once, then manage the rest from the dashboard.</p>

          <form onSubmit={handleSubmit} className="mt-8 grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <AuthField
                label="Full name"
                name="name"
                value={form.name}
                onChange={handleChange}
                autoComplete="name"
                error={errors.name}
                required
              />
            </div>

            <div className="sm:col-span-2">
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
            </div>

            <div className="sm:col-span-2">
              <AuthField
                label="Password"
                name="password"
                type="password"
                value={form.password}
                onChange={handleChange}
                autoComplete="new-password"
                error={errors.password}
                required
              />
            </div>

            <div className="sm:col-span-2">
              <AuthField
                label="LinkedIn email"
                name="linkedin_email"
                type="email"
                value={form.linkedin_email}
                onChange={handleChange}
                autoComplete="username"
                error={errors.linkedin_email}
                required
              />
            </div>

            <div className="sm:col-span-2">
              <AuthField
                label="LinkedIn password"
                name="linkedin_password"
                type="password"
                value={form.linkedin_password}
                onChange={handleChange}
                autoComplete="new-password"
                error={errors.linkedin_password}
                required
              />
            </div>

            <label className="sm:col-span-2 flex items-center gap-3 rounded-2xl border border-[color:var(--border)] px-4 py-3 text-sm">
              <input
                name="remember_me"
                type="checkbox"
                checked={form.remember_me}
                onChange={handleChange}
                className="h-4 w-4 rounded border-[color:var(--border)]"
              />
              Keep me signed in on this device
            </label>

            {error ? <p className="sm:col-span-2 text-sm text-red-600">{error}</p> : null}

            <button type="submit" disabled={!canSubmit} className="button-primary sm:col-span-2">
              {submitting ? <LoadingSpinner label="Creating account..." /> : <><ArrowRight size={16} /> Create account</>}
            </button>
          </form>

          <p className="mt-6 text-sm muted-text">
            Already have an account?{" "}
            <Link to="/login" className="font-medium underline underline-offset-4">
              Log in
            </Link>
          </p>
        </section>
      </div>
    </div>
  );
}
