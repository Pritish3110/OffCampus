import { ExternalLink, X } from "lucide-react";
import CategoryBadge from "./CategoryBadge";
import StatusBadge from "./StatusBadge";

export default function JobDetailsModal({ job, onClose, onApply }) {
  if (!job) {
    return null;
  }

  const feasibility = job.feasibility || job.apply_mode || "manual";
  const requiresManualFlow = job.category === "Manual Apply" || feasibility !== "easy_apply";
  const scoreValue = job.match_percentage ?? (job.relevance_score != null ? Math.round(job.relevance_score * 100) : null);
  const scoreLabel = scoreValue != null ? `${scoreValue}%` : "Not scored yet";

  return (
    <div className="modal-backdrop fixed inset-0 z-50 flex items-center justify-center px-4">
      <div className="surface-card w-full max-w-2xl p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="section-kicker">Job Details</p>
            <h2 className="mt-2 text-2xl font-semibold">{job.title}</h2>
            <p className="mt-1 text-sm muted-text">{job.company}</p>
          </div>

          <button type="button" onClick={onClose} className="button-secondary !p-2">
            <X size={18} />
          </button>
        </div>

        <div className="panel-muted mt-6 grid gap-4 rounded-2xl p-4 sm:grid-cols-2">
          <div>
            <p className="section-kicker">Title</p>
            <p className="mt-2 text-sm">{job.title}</p>
          </div>
          <div>
            <p className="section-kicker">Company</p>
            <p className="mt-2 text-sm">{job.company}</p>
          </div>
          <div>
            <p className="section-kicker">Location</p>
            <p className="mt-2 text-sm">{job.location || "Remote / Unspecified"}</p>
          </div>
          <div>
            <p className="section-kicker">Platform</p>
            <p className="mt-2 text-sm">{job.platform || job.source || "Unknown"}</p>
          </div>
          <div>
            <p className="section-kicker">Category</p>
            <div className="mt-2">
              <CategoryBadge category={job.category} />
            </div>
          </div>
          <div>
            <p className="section-kicker">Status</p>
            <div className="mt-2">
              <StatusBadge status={job.status} />
            </div>
          </div>
          <div>
            <p className="section-kicker">Posted</p>
            <p className="mt-2 text-sm">{job.posted_label || "Unknown"}</p>
          </div>
          <div>
            <p className="section-kicker">Relevance Score</p>
            <p className="mt-2 text-sm">{scoreLabel}</p>
          </div>
          <div>
            <p className="section-kicker">Feasibility</p>
            <p className="mt-2 text-sm">{feasibility}</p>
          </div>
          <div>
            <p className="section-kicker">Applied Date</p>
            <p className="mt-2 text-sm">{job.applied_date ? new Date(job.applied_date).toLocaleString() : "Not applied yet"}</p>
          </div>
          <div className="sm:col-span-2">
            <p className="section-kicker">Source</p>
            <p className="mt-2 text-sm">{job.source || "Unknown"}</p>
          </div>
          {job.manual_reason ? (
            <div className="sm:col-span-2">
              <p className="section-kicker">Manual Reason</p>
              <p className="mt-2 text-sm muted-text">{job.manual_reason}</p>
            </div>
          ) : null}
          <div className="sm:col-span-2">
            <p className="section-kicker">Job Link</p>
            <p className="mt-2 break-all text-sm muted-text">{job.link}</p>
          </div>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
          <a
            href={job.link}
            target="_blank"
            rel="noreferrer"
            className="button-secondary"
          >
            <ExternalLink size={16} />
            Open job
          </a>

          <button type="button" onClick={() => onApply(job)} className="button-primary">
            {requiresManualFlow ? "Continue" : "Apply"}
          </button>
        </div>
      </div>
    </div>
  );
}
