import { useEffect, useState } from "react";
import { Plus, Save, Trash2, UploadCloud } from "lucide-react";
import { fetchProfile, updateProfile, uploadResume } from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import { useToast } from "../components/ToastProvider";

const blankEducation = {
  degree: "",
  university: "",
  gpa: "",
  graduation_year: ""
};

const blankExperience = {
  role: "",
  company: "",
  duration: "",
  description: ""
};

const initialForm = {
  full_name: "",
  email: "",
  phone_number: "",
  location: "",
  skills: [],
  education: [{ ...blankEducation }],
  experience: [{ ...blankExperience }],
  preferred_title: "Software Engineer",
  preferred_location: "India",
  linkedin_email: "",
  linkedin_password: "",
  gmail_email: "",
  gmail_password: "",
  email_auto_scan_enabled: false
};

function SectionHeader({ label, title, description }) {
  return (
    <div>
      <p className="section-label">{label}</p>
      <h2 className="mt-2 text-xl font-semibold text-primary">{title}</h2>
      <p className="mt-2 text-sm text-secondary">{description}</p>
    </div>
  );
}

function ArrayHeader({ title, onAdd }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <h3 className="text-base font-semibold text-primary">{title}</h3>
      {onAdd ? (
        <button type="button" onClick={onAdd} className="button-secondary !px-3 !py-2">
          <Plus size={15} />
          Add
        </button>
      ) : null}
    </div>
  );
}

export default function ProfilePage() {
  const [form, setForm] = useState(initialForm);
  const [skillInput, setSkillInput] = useState("");
  const [resumeName, setResumeName] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const { pushToast } = useToast();

  useEffect(() => {
    const loadProfile = async () => {
      setLoading(true);
      try {
        const profile = await fetchProfile();
        setForm({
          full_name: profile.full_name || "",
          email: profile.email || "",
          phone_number: profile.phone_number || "",
          location: profile.location || "",
          skills: profile.skills?.length ? profile.skills : [],
          education: profile.education?.length ? profile.education : [{ ...blankEducation }],
          experience: profile.experience?.length ? profile.experience : [{ ...blankExperience }],
          preferred_title: profile.preferred_title || "Software Engineer",
          preferred_location: profile.preferred_location || "India",
          linkedin_email: profile.linkedin_email || "",
          linkedin_password: "",
          gmail_email: profile.gmail_email || "",
          gmail_password: "",
          email_auto_scan_enabled: Boolean(profile.email_auto_scan_enabled)
        });
        setResumeName(profile.resume_path || "");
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

  const updateArrayField = (field, index, key, value) => {
    setForm((current) => ({
      ...current,
      [field]: current[field].map((item, itemIndex) => (
        itemIndex === index ? { ...item, [key]: value } : item
      ))
    }));
  };

  const addSkill = () => {
    const cleaned = skillInput.trim();
    if (!cleaned || form.skills.includes(cleaned)) {
      setSkillInput("");
      return;
    }

    setForm((current) => ({ ...current, skills: [...current.skills, cleaned] }));
    setSkillInput("");
  };

  const removeSkill = (skill) => {
    setForm((current) => ({
      ...current,
      skills: current.skills.filter((item) => item !== skill)
    }));
  };

  const addEducation = () => {
    setForm((current) => ({ ...current, education: [...current.education, { ...blankEducation }] }));
  };

  const removeEducation = (index) => {
    setForm((current) => ({
      ...current,
      education: current.education.filter((_, itemIndex) => itemIndex !== index)
    }));
  };

  const addExperience = () => {
    setForm((current) => ({ ...current, experience: [...current.experience, { ...blankExperience }] }));
  };

  const removeExperience = (index) => {
    setForm((current) => ({
      ...current,
      experience: current.experience.filter((_, itemIndex) => itemIndex !== index)
    }));
  };

  const handleSave = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      const updated = await updateProfile({
        full_name: form.full_name,
        phone_number: form.phone_number,
        location: form.location,
        skills: form.skills,
        education: form.education,
        experience: form.experience,
        preferred_title: form.preferred_title,
        preferred_location: form.preferred_location,
        linkedin_email: form.linkedin_email,
        linkedin_password: form.linkedin_password,
        gmail_email: form.gmail_email,
        gmail_password: form.gmail_password,
        email_auto_scan_enabled: form.email_auto_scan_enabled
      });
      pushToast("Profile saved", "SUCCESS");
      setForm({
        full_name: updated.full_name || "",
        email: updated.email || "",
        phone_number: updated.phone_number || "",
        location: updated.location || "",
        skills: updated.skills?.length ? updated.skills : [],
        education: updated.education?.length ? updated.education : [{ ...blankEducation }],
        experience: updated.experience?.length ? updated.experience : [{ ...blankExperience }],
        preferred_title: updated.preferred_title || "Software Engineer",
        preferred_location: updated.preferred_location || "India",
        linkedin_email: updated.linkedin_email || "",
        linkedin_password: "",
        gmail_email: updated.gmail_email || "",
        gmail_password: "",
        email_auto_scan_enabled: Boolean(updated.email_auto_scan_enabled)
      });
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
      pushToast("Resume uploaded", "SUCCESS");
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
    <div className="grid gap-6 xl:grid-cols-[1.08fr_0.92fr]">
      <section className="surface-card p-5">
        <SectionHeader
          label="Profile"
          title="Automation profile"
          description="Keep your profile complete so the backend can scrape cleanly, fill Easy Apply forms, and scan Gmail for status changes."
        />

        <form onSubmit={handleSave} className="mt-6 space-y-8">
          <section className="space-y-4">
            <ArrayHeader title="Personal" />
            <div className="grid gap-4 lg:grid-cols-2">
              <label className="block">
                <span className="mb-2 block text-sm text-primary">Full Name</span>
                <input name="full_name" value={form.full_name} onChange={handleChange} className="input-shell" />
              </label>
              <label className="block">
                <span className="mb-2 block text-sm text-primary">Email</span>
                <input value={form.email} readOnly className="input-shell cursor-not-allowed opacity-80" />
              </label>
              <label className="block">
                <span className="mb-2 block text-sm text-primary">Phone Number</span>
                <input name="phone_number" value={form.phone_number} onChange={handleChange} className="input-shell" />
              </label>
              <label className="block">
                <span className="mb-2 block text-sm text-primary">Location</span>
                <input name="location" value={form.location} onChange={handleChange} className="input-shell" />
              </label>
            </div>
          </section>

          <section className="space-y-4">
            <ArrayHeader title="Education" onAdd={addEducation} />
            <div className="space-y-4">
              {form.education.map((item, index) => (
                <div key={`education-${index}`} className="surface-muted p-4">
                  <div className="mb-4 flex items-center justify-between gap-3">
                    <p className="text-sm font-medium text-primary">Education {index + 1}</p>
                    {form.education.length > 1 ? (
                      <button type="button" onClick={() => removeEducation(index)} className="button-secondary !px-3 !py-2">
                        <Trash2 size={15} />
                        Remove
                      </button>
                    ) : null}
                  </div>
                  <div className="grid gap-4 lg:grid-cols-2">
                    <input className="input-shell" placeholder="Degree" value={item.degree} onChange={(event) => updateArrayField("education", index, "degree", event.target.value)} />
                    <input className="input-shell" placeholder="University" value={item.university} onChange={(event) => updateArrayField("education", index, "university", event.target.value)} />
                    <input className="input-shell" placeholder="GPA" value={item.gpa} onChange={(event) => updateArrayField("education", index, "gpa", event.target.value)} />
                    <input className="input-shell" placeholder="Graduation Year" value={item.graduation_year} onChange={(event) => updateArrayField("education", index, "graduation_year", event.target.value)} />
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section className="space-y-4">
            <ArrayHeader title="Experience" onAdd={addExperience} />
            <div className="space-y-4">
              {form.experience.map((item, index) => (
                <div key={`experience-${index}`} className="surface-muted p-4">
                  <div className="mb-4 flex items-center justify-between gap-3">
                    <p className="text-sm font-medium text-primary">Experience {index + 1}</p>
                    {form.experience.length > 1 ? (
                      <button type="button" onClick={() => removeExperience(index)} className="button-secondary !px-3 !py-2">
                        <Trash2 size={15} />
                        Remove
                      </button>
                    ) : null}
                  </div>
                  <div className="grid gap-4 lg:grid-cols-2">
                    <input className="input-shell" placeholder="Role" value={item.role} onChange={(event) => updateArrayField("experience", index, "role", event.target.value)} />
                    <input className="input-shell" placeholder="Company" value={item.company} onChange={(event) => updateArrayField("experience", index, "company", event.target.value)} />
                    <input className="input-shell lg:col-span-2" placeholder="Duration" value={item.duration} onChange={(event) => updateArrayField("experience", index, "duration", event.target.value)} />
                    <textarea className="input-shell lg:col-span-2" rows="4" placeholder="Description" value={item.description} onChange={(event) => updateArrayField("experience", index, "description", event.target.value)} />
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section className="space-y-4">
            <h3 className="text-base font-semibold text-primary">Skills</h3>
            <div className="flex flex-wrap gap-2">
              {form.skills.map((skill) => (
                <button
                  key={skill}
                  type="button"
                  onClick={() => removeSkill(skill)}
                  className="rounded-full border border-[color:var(--border)] bg-[color:var(--panel)] px-3 py-1 text-sm text-primary"
                >
                  {skill} ×
                </button>
              ))}
            </div>
            <div className="flex gap-3">
              <input
                value={skillInput}
                onChange={(event) => setSkillInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    addSkill();
                  }
                }}
                className="input-shell"
                placeholder="Add a skill and press Enter"
              />
              <button type="button" onClick={addSkill} className="button-secondary">
                Add skill
              </button>
            </div>
          </section>

          <section className="grid gap-4 lg:grid-cols-2">
            <label className="block">
              <span className="mb-2 block text-sm text-primary">Preferred Title</span>
              <input name="preferred_title" value={form.preferred_title} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm text-primary">Preferred Location</span>
              <input name="preferred_location" value={form.preferred_location} onChange={handleChange} className="input-shell" />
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
            label="Resume"
            title="Upload application resume"
            description="Headless Easy Apply uses this file whenever LinkedIn requests a resume upload."
          />

          <label className="mt-5 flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-[color:var(--border)] bg-[color:var(--panel)] px-6 py-14 text-center transition hover:border-[color:var(--text-primary)]/40">
            <UploadCloud size={28} className="text-secondary" />
            <span className="mt-3 text-sm font-medium text-primary">Choose resume file</span>
            <span className="mt-1 text-xs text-secondary">{resumeName || "No file uploaded yet"}</span>
            <input type="file" accept=".pdf" className="hidden" onChange={handleResumeUpload} />
          </label>
        </section>

        <section className="surface-card p-5">
          <SectionHeader
            label="LinkedIn"
            title="LinkedIn credentials"
            description="These credentials stay in the backend and power scraping plus Easy Apply automation."
          />

          <div className="mt-5 space-y-4">
            <label className="block">
              <span className="mb-2 block text-sm text-primary">LinkedIn Email</span>
              <input name="linkedin_email" value={form.linkedin_email} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm text-primary">LinkedIn Password</span>
              <input
                name="linkedin_password"
                type="password"
                value={form.linkedin_password}
                onChange={handleChange}
                placeholder="Leave blank to keep current value"
                className="input-shell"
              />
            </label>
          </div>
        </section>

        <section className="surface-card p-5">
          <SectionHeader
            label="Email scan"
            title="Gmail tracking"
            description="Use a Gmail app password so the backend can scan LinkedIn updates and sync statuses like Interview or Offer."
          />

          <div className="mt-5 space-y-4">
            <label className="block">
              <span className="mb-2 block text-sm text-primary">Gmail Address</span>
              <input name="gmail_email" value={form.gmail_email} onChange={handleChange} className="input-shell" />
            </label>
            <label className="block">
              <span className="mb-2 block text-sm text-primary">Gmail App Password</span>
              <input
                name="gmail_password"
                type="password"
                value={form.gmail_password}
                onChange={handleChange}
                placeholder="Leave blank to keep current value"
                className="input-shell"
              />
            </label>
            <label className="surface-muted flex items-center gap-3 px-4 py-3 text-sm text-primary">
              <input
                type="checkbox"
                name="email_auto_scan_enabled"
                checked={form.email_auto_scan_enabled}
                onChange={handleChange}
                className="h-4 w-4 rounded border-[color:var(--border)]"
              />
              Enable auto email scanning
            </label>
          </div>
        </section>
      </aside>
    </div>
  );
}
