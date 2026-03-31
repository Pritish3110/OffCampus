import { useEffect, useState } from "react";
import { Save, UploadCloud } from "lucide-react";
import { fetchProfile, updateProfile, uploadResume } from "../api/client";
import { useAuth } from "../auth/AuthProvider";
import LoadingSpinner from "../components/LoadingSpinner";
import PageSkeleton from "../components/PageSkeleton";
import TagInput from "../components/TagInput";
import { useToast } from "../components/ToastProvider";

const initialForm = {
  email: "",
  full_name: "",
  phone_number: "",
  degree: "",
  university: "",
  graduation_year: "",
  current_role: "",
  current_company: "",
  experience_duration: "",
  skills: "",
  preferred_title: "Software Engineer",
  preferred_location: "India",
  linkedin_email: "",
  linkedin_password: "",
  email_scan_address: "",
  email_scan_password: "",
  email_scan_enabled: false,
  email_scan_auto: false
};

function SectionHeader({ kicker, title, description }) {
  return (
    <div>
      <p className="section-kicker">{kicker}</p>
      <h2 className="section-title mt-2">{title}</h2>
      {description ? <p className="body-copy mt-2">{description}</p> : null}
    </div>
  );
}

function ResumeInsight({ label, value }) {
  return (
    <div className="panel-muted rounded-2xl px-4 py-3">
      <p className="section-kicker">{label}</p>
      <p className="mt-2 text-sm">{value}</p>
    </div>
  );
}

export default function ProfilePage() {
  const [form, setForm] = useState(initialForm);
  const [resumeName, setResumeName] = useState("");
  const [resumeInsights, setResumeInsights] = useState({
    topSkills: [],
    topRoles: [],
    keywordFrequency: [],
    suggestedQuery: "",
    lastAnalyzedAt: ""
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [emailPasswordSet, setEmailPasswordSet] = useState(false);
  const { refreshUser } = useAuth();
  const { pushToast } = useToast();

  useEffect(() => {
    const loadProfile = async () => {
      setLoading(true);
      try {
        const profile = await fetchProfile();
        setForm({
          email: profile.email || "",
          full_name: profile.full_name || "",
          phone_number: profile.phone_number || "",
          degree: profile.degree || "",
          university: profile.university || "",
          graduation_year: profile.graduation_year || "",
          current_role: profile.current_role || "",
          current_company: profile.current_company || "",
          experience_duration: profile.experience_duration || "",
          skills: profile.skills || "",
          preferred_title: profile.preferred_title || "Software Engineer",
          preferred_location: profile.preferred_location || "India",
          linkedin_email: profile.linkedin_email || "",
          linkedin_password: "",
          email_scan_address: profile.email_scan_address || "",
          email_scan_password: "",
          email_scan_enabled: Boolean(profile.email_scan_enabled),
          email_scan_auto: Boolean(profile.email_scan_auto)
        });
        setResumeName(profile.resume_path || "");
        setEmailPasswordSet(Boolean(profile.email_scan_password_set));
        setResumeInsights({
          topSkills: profile.resume_top_skills || [],
          topRoles: profile.resume_top_roles || [],
          keywordFrequency: profile.resume_keyword_frequency || [],
          suggestedQuery: profile.suggested_search_query || "",
          lastAnalyzedAt: profile.resume_last_analyzed_at || ""
        });
      } finally {
        setLoading(false);
      }
    };

    loadProfile();
  }, []);

  const handleChange = (event) => {
    const { name, value, type, checked } = event.target;
    setForm((current) => ({
      ...current,
      [name]: type === "checkbox" ? checked : value
    }));
  };

  const handleSave = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      const payload = { ...form };
      if (!payload.linkedin_password) {
        delete payload.linkedin_password;
      }
      if (!payload.email_scan_password) {
        delete payload.email_scan_password;
      }

      const updated = await updateProfile(payload);
      setForm((current) => ({
        ...current,
        linkedin_password: "",
        email_scan_password: "",
        email_scan_auto: updated.email_scan_auto,
        email_scan_enabled: updated.email_scan_enabled
      }));
      setEmailPasswordSet(Boolean(updated.email_scan_password_set));
      await refreshUser();
      pushToast("Profile saved.", "INFO");
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to save profile.", "ERROR");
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
      pushToast("Resume uploaded.", "INFO");
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to upload resume.", "ERROR");
    }
  };

  if (loading) {
    return <PageSkeleton cards={2} rows={4} />;
  }

  return (
    <div className="page-shell grid gap-6 xl:grid-cols-[1.08fr_0.92fr]">
      <section className="surface-card p-5">
        <SectionHeader
          kicker="Profile"
          title="Complete application profile"
          description="Keep your personal, education, experience, LinkedIn, and email-scanning details current so automation can fill forms cleanly."
        />

        <form onSubmit={handleSave} className="mt-6 space-y-8">
          <section className="grid gap-4 lg:grid-cols-2">
            <div className="lg:col-span-2">
              <SectionHeader kicker="Personal" title="Basic details" />
            </div>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">Name</span>
              <input name="full_name" value={form.full_name} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">Email</span>
              <input name="email" type="email" value={form.email} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block lg:col-span-2">
              <span className="mb-2 block text-sm font-medium">Phone</span>
              <input name="phone_number" value={form.phone_number} onChange={handleChange} className="input-shell" />
            </label>
          </section>

          <section className="grid gap-4 lg:grid-cols-3">
            <div className="lg:col-span-3">
              <SectionHeader kicker="Education" title="Academic details" />
            </div>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">Degree</span>
              <input name="degree" value={form.degree} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">University</span>
              <input name="university" value={form.university} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">Graduation Year</span>
              <input name="graduation_year" value={form.graduation_year} onChange={handleChange} className="input-shell" />
            </label>
          </section>

          <section className="grid gap-4 lg:grid-cols-3">
            <div className="lg:col-span-3">
              <SectionHeader kicker="Experience" title="Work details" />
            </div>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">Role</span>
              <input name="current_role" value={form.current_role} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">Company</span>
              <input name="current_company" value={form.current_company} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">Duration</span>
              <input name="experience_duration" value={form.experience_duration} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block lg:col-span-3">
              <span className="mb-2 block text-sm font-medium">Skills</span>
              <TagInput value={form.skills} onChange={(skills) => setForm((current) => ({ ...current, skills }))} />
            </label>
          </section>

          <section className="grid gap-4 lg:grid-cols-2">
            <div className="lg:col-span-2">
              <SectionHeader kicker="Automation" title="Search and LinkedIn settings" />
            </div>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">Preferred Title</span>
              <input name="preferred_title" value={form.preferred_title} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">Preferred Location</span>
              <input name="preferred_location" value={form.preferred_location} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">LinkedIn Email</span>
              <input name="linkedin_email" type="email" value={form.linkedin_email} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">LinkedIn Password</span>
              <input
                name="linkedin_password"
                type="password"
                value={form.linkedin_password}
                onChange={handleChange}
                placeholder="Leave blank to keep current value"
                className="input-shell"
              />
            </label>
          </section>

          <section className="grid gap-4 lg:grid-cols-2">
            <div className="lg:col-span-2">
              <SectionHeader
                kicker="Email Scan"
                title="LinkedIn inbox updates"
                description="Use a Gmail address and app password so the backend can scan LinkedIn update emails securely via IMAP."
              />
            </div>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">Gmail Address</span>
              <input name="email_scan_address" type="email" value={form.email_scan_address} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm font-medium">Gmail App Password</span>
              <input
                name="email_scan_password"
                type="password"
                value={form.email_scan_password}
                onChange={handleChange}
                placeholder={emailPasswordSet ? "Saved. Enter a new one to replace it." : "Enter Gmail app password"}
                className="input-shell"
              />
            </label>
            <label className="panel-muted flex items-center gap-3 rounded-2xl px-4 py-3 text-sm">
              <input
                type="checkbox"
                name="email_scan_enabled"
                checked={form.email_scan_enabled}
                onChange={handleChange}
                className="h-4 w-4 rounded border-[color:var(--border)]"
              />
              Enable backend email scanning
            </label>
            <label className="panel-muted flex items-center gap-3 rounded-2xl px-4 py-3 text-sm">
              <input
                type="checkbox"
                name="email_scan_auto"
                checked={form.email_scan_auto}
                onChange={handleChange}
                className="h-4 w-4 rounded border-[color:var(--border)]"
              />
              Enable auto scan while dashboard is open
            </label>
          </section>

          <button type="submit" disabled={saving} className="button-primary w-full">
            {saving ? <LoadingSpinner label="Saving..." /> : <><Save size={16} /> Save profile</>}
          </button>
        </form>
      </section>

      <aside className="space-y-6">
        <section className="surface-card p-5">
          <SectionHeader
            kicker="Resume"
            title="Upload application resume"
            description="Easy Apply will attach your uploaded resume, and scrape mode can analyze PDF or TXT files."
          />

          <label className="panel-muted mt-5 flex cursor-pointer flex-col items-center justify-center rounded-2xl border-dashed px-6 py-14 text-center transition hover:opacity-90">
            <UploadCloud size={28} className="muted-icon" />
            <span className="mt-3 text-sm font-medium">Choose resume file</span>
            <span className="mt-1 text-xs muted-text">{resumeName || "No file uploaded yet"}</span>
            <input type="file" accept=".pdf,.txt,text/plain,application/pdf" className="hidden" onChange={handleResumeUpload} />
          </label>
        </section>

        <section className="surface-card p-5">
          <SectionHeader
            kicker="Resume Intelligence"
            title="Analysis summary"
            description="Each scrape re-analyzes your latest resume and refreshes the recommendation query."
          />

          <div className="mt-5 space-y-3">
            <ResumeInsight label="Suggested query" value={resumeInsights.suggestedQuery || "Run a scrape after uploading a resume to generate a query."} />
            <ResumeInsight
              label="Top skills"
              value={resumeInsights.topSkills.length ? resumeInsights.topSkills.join(", ") : "No skill keywords extracted yet."}
            />
            <ResumeInsight
              label="Top roles"
              value={resumeInsights.topRoles.length ? resumeInsights.topRoles.join(", ") : "No role signals extracted yet."}
            />
            <ResumeInsight
              label="Keyword frequency"
              value={
                resumeInsights.keywordFrequency.length
                  ? resumeInsights.keywordFrequency
                      .slice(0, 5)
                      .map((item) => `${item.term} (${item.count})`)
                      .join(", ")
                  : "No keyword frequency data yet."
              }
            />
            <ResumeInsight
              label="Last analyzed"
              value={resumeInsights.lastAnalyzedAt ? new Date(resumeInsights.lastAnalyzedAt).toLocaleString() : "Not analyzed yet."}
            />
          </div>
        </section>

        <section className="surface-card p-5">
          <SectionHeader
            kicker="Tips"
            title="Automation notes"
            description="A few small profile improvements make the automation much smoother."
          />
          <ul className="mt-4 space-y-3 text-sm leading-6 muted-text">
            <li>Use a phone number format LinkedIn accepts without extra editing.</li>
            <li>Keep your current role, company, and degree updated for form auto-fill.</li>
            <li>Use a Gmail app password instead of your normal Gmail password for IMAP scanning.</li>
            <li>Store skills as focused tags so follow-up questions stay relevant.</li>
          </ul>
        </section>
      </aside>
    </div>
  );
}
