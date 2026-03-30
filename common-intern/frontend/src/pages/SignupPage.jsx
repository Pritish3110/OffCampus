import { Link, useNavigate } from "react-router-dom";
import { useState } from "react";
import { useAuth } from "../auth/AuthProvider";
import LoadingSpinner from "../components/LoadingSpinner";

const initialForm = {
  name: "",
  email: "",
  password: "",
  linkedin_email: "",
  linkedin_password: ""
};

export default function SignupPage() {
  const navigate = useNavigate();
  const { signup } = useAuth();
  const [form, setForm] = useState(initialForm);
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
      await signup(form);
      navigate("/dashboard");
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "Signup failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center px-4 py-10">
      <div className="surface-card grid w-full max-w-6xl overflow-hidden lg:grid-cols-[0.95fr_1.05fr]">
        <section className="border-b border-[#222222] bg-[#0d0d0d] p-10 lg:border-b-0 lg:border-r">
          <p className="text-xs uppercase tracking-[0.2em] text-white/45">Create account</p>
          <h1 className="mt-6 text-4xl font-semibold leading-tight text-white">
            Build your automation workspace.
          </h1>
          <p className="mt-4 max-w-lg text-base leading-7 text-white/60">
            Store your LinkedIn credentials securely in the backend, save your resume and profile data, and start background scraping from the dashboard.
          </p>
        </section>

        <section className="p-8 sm:p-10">
          <p className="text-xs uppercase tracking-[0.2em] text-white/45">Signup</p>
          <h2 className="mt-3 text-3xl font-semibold text-white">Create an account</h2>
          <p className="mt-2 text-sm text-white/55">Everything runs through this account once you are inside.</p>

          <form onSubmit={handleSubmit} className="mt-8 grid gap-4 sm:grid-cols-2">
            <label className="block sm:col-span-2">
              <span className="mb-2 block text-sm font-medium text-white">Name</span>
              <input name="name" value={form.name} onChange={handleChange} className="input-shell" />
            </label>

            <label className="block sm:col-span-2">
              <span className="mb-2 block text-sm font-medium text-white">Email</span>
              <input name="email" type="email" value={form.email} onChange={handleChange} className="input-shell" />
            </label>

            <label className="block sm:col-span-2">
              <span className="mb-2 block text-sm font-medium text-white">Password</span>
              <input name="password" type="password" value={form.password} onChange={handleChange} className="input-shell" />
            </label>

            <label className="block sm:col-span-2">
              <span className="mb-2 block text-sm font-medium text-white">LinkedIn Email</span>
              <input name="linkedin_email" type="email" value={form.linkedin_email} onChange={handleChange} className="input-shell" />
            </label>

            <label className="block sm:col-span-2">
              <span className="mb-2 block text-sm font-medium text-white">LinkedIn Password</span>
              <input name="linkedin_password" type="password" value={form.linkedin_password} onChange={handleChange} className="input-shell" />
            </label>

            {error ? <p className="sm:col-span-2 text-sm text-white/70">{error}</p> : null}

            <button type="submit" disabled={submitting} className="button-primary sm:col-span-2">
              {submitting ? <LoadingSpinner label="Creating account..." /> : "Create account"}
            </button>
          </form>

          <p className="mt-6 text-sm text-white/55">
            Already have an account?{" "}
            <Link to="/login" className="font-medium text-white underline underline-offset-4">
              Log in
            </Link>
          </p>
        </section>
      </div>
    </div>
  );
}
