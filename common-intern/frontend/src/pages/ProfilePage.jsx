import { useEffect, useState } from "react";
import { Save, UploadCloud } from "lucide-react";
import { fetchProfile, updateProfile, uploadResume } from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import { useToast } from "../components/ToastProvider";

const initialForm = {
  full_name: "",
  phone_number: "",
  skills: "",
  experience: "",
  education: "",
  preferred_title: "Software Engineer",
  preferred_location: "India",
  linkedin_email: "",
  linkedin_password: ""
};

export default function ProfilePage() {
  const [form, setForm] = useState(initialForm);
  const [resumeName, setResumeName] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const { pushToast } = useToast();

  useEffect(() => {
    const loadProfile = async () => {
      setLoading(true);
      try {
        const profile = await fetchProfile();
        setForm((current) => ({
          ...current,
          full_name: profile.full_name || "",
          phone_number: profile.phone_number || "",
          skills: profile.skills || "",
          experience: profile.experience || "",
          education: profile.education || "",
          preferred_title: profile.preferred_title || "Software Engineer",
          preferred_location: profile.preferred_location || "India"
        }));
        setResumeName(profile.resume_path || "");
      } finally {
        setLoading(false);
      }
    };
    loadProfile();
  }, []);

  const handleChange = (event) => {
    setForm({ ...form, [event.target.name]: event.target.value });
  };

  const handleSave = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await updateProfile(form);
      pushToast("Profile saved", "INFO");
      setForm((current) => ({ ...current, linkedin_password: "" }));
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to save profile", "ERROR");
    } finally {
      setSaving(false);
    }
  };

  const handleResumeUpload = async (event) => {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }

    try {
      const updated = await uploadResume(file);
      setResumeName(updated.resume_path || file.name);
      pushToast("Resume uploaded", "INFO");
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to upload resume", "ERROR");
    }
  };

  if (loading) {
    return (
      <div className="surface-card flex items-center justify-center p-8">
        <LoadingSpinner label="Loading profile..." />
      </div>
    );
  }

  return (
    <div className="grid gap-6 xl:grid-cols-[1.05fr_0.95fr]">
      <section className="surface-card p-5">
        <p className="text-xs uppercase tracking-[0.18em] text-white/45">Profile</p>
        <h1 className="mt-2 text-3xl font-semibold text-white">Automation profile</h1>
        <p className="mt-2 text-sm text-white/55">
          Keep your resume, job preferences, and LinkedIn credentials current so the backend can apply cleanly.
        </p>

        <form onSubmit={handleSave} className="mt-6 grid gap-4 lg:grid-cols-2">
          <label className="block">
            <span className="mb-2 block text-sm text-white">Full Name</span>
            <input name="full_name" value={form.full_name} onChange={handleChange} className="input-shell" />
          </label>
          <label className="block">
            <span className="mb-2 block text-sm text-white">Phone Number</span>
            <input name="phone_number" value={form.phone_number} onChange={handleChange} className="input-shell" />
          </label>
          <label className="block">
            <span className="mb-2 block text-sm text-white">Preferred Title</span>
            <input name="preferred_title" value={form.preferred_title} onChange={handleChange} className="input-shell" />
          </label>
          <label className="block">
            <span className="mb-2 block text-sm text-white">Preferred Location</span>
            <input name="preferred_location" value={form.preferred_location} onChange={handleChange} className="input-shell" />
          </label>
          <label className="block lg:col-span-2">
            <span className="mb-2 block text-sm text-white">Skills</span>
            <textarea name="skills" rows="3" value={form.skills} onChange={handleChange} className="input-shell" />
          </label>
          <label className="block lg:col-span-2">
            <span className="mb-2 block text-sm text-white">Experience</span>
            <textarea name="experience" rows="4" value={form.experience} onChange={handleChange} className="input-shell" />
          </label>
          <label className="block lg:col-span-2">
            <span className="mb-2 block text-sm text-white">Education</span>
            <textarea name="education" rows="4" value={form.education} onChange={handleChange} className="input-shell" />
          </label>
          <label className="block">
            <span className="mb-2 block text-sm text-white">LinkedIn Email</span>
            <input
              name="linkedin_email"
              type="email"
              value={form.linkedin_email}
              onChange={handleChange}
              placeholder="Update only if it changed"
              className="input-shell"
            />
          </label>
          <label className="block">
            <span className="mb-2 block text-sm text-white">LinkedIn Password</span>
            <input
              name="linkedin_password"
              type="password"
              value={form.linkedin_password}
              onChange={handleChange}
              placeholder="Leave blank to keep current value"
              className="input-shell"
            />
          </label>
          <button type="submit" disabled={saving} className="button-primary lg:col-span-2">
            {saving ? <LoadingSpinner label="Saving..." /> : <><Save size={16} /> Save profile</>}
          </button>
        </form>
      </section>

      <aside className="space-y-6">
        <section className="surface-card p-5">
          <p className="text-xs uppercase tracking-[0.18em] text-white/45">Resume</p>
          <h2 className="mt-2 text-xl font-semibold text-white">Upload application resume</h2>
          <p className="mt-2 text-sm text-white/55">
            Headless Easy Apply uses this file whenever LinkedIn asks for a resume upload.
          </p>

          <label className="mt-5 flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-[#333333] bg-[#0d0d0d] px-6 py-14 text-center transition hover:border-white/40">
            <UploadCloud size={28} className="text-white/70" />
            <span className="mt-3 text-sm font-medium text-white">Choose resume file</span>
            <span className="mt-1 text-xs text-white/50">{resumeName || "No file uploaded yet"}</span>
            <input type="file" className="hidden" onChange={handleResumeUpload} />
          </label>
        </section>

        <section className="surface-card p-5">
          <p className="text-xs uppercase tracking-[0.18em] text-white/45">Notes</p>
          <h2 className="mt-2 text-xl font-semibold text-white">Profile tips</h2>
          <ul className="mt-4 space-y-3 text-sm text-white/55">
            <li>Use a valid phone format that LinkedIn accepts without manual correction.</li>
            <li>Refresh your preferred role and location before each new scrape cycle.</li>
            <li>Keep skills specific so follow-up answers remain relevant.</li>
          </ul>
        </section>
      </aside>
    </div>
  );
}
