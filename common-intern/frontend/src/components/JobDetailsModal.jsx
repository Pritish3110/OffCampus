import { ExternalLink, X } from "lucide-react";
import StatusBadge from "./StatusBadge";

export default function JobDetailsModal({ job, onClose, onApply, busy = false }) {
  if (!job) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 px-4">
      <div className="surface-card w-full max-w-2xl p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="section-label">Job Details</p>
            <h2 className="mt-2 text-2xl font-semibold text-primary">{job.title}</h2>
            <p className="mt-1 text-sm text-secondary">{job.company}</p>
          </div>

          <button type="button" onClick={onClose} className="button-secondary !p-2">
            <X size={18} />
          </button>
        </div>

        <div className="mt-6 grid gap-4 surface-muted p-4 sm:grid-cols-2">
          <div>
            <p className="section-label">Title</p>
            <p className="mt-2 text-sm text-primary">{job.title}</p>
          </div>
          <div>
            <p className="section-label">Company</p>
            <p className="mt-2 text-sm text-primary">{job.company}</p>
          </div>
          <div>
            <p className="section-label">Status</p>
            <div className="mt-2">
              <StatusBadge status={job.status} />
            </div>
          </div>
          <div>
            <p className="section-label">Applied Date</p>
            <p className="mt-2 text-sm text-primary">
              {job.applied_date ? new Date(job.applied_date).toLocaleString() : "Not applied yet"}
            </p>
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
            Open LinkedIn
          </a>

          <button type="button" onClick={() => onApply(job)} disabled={busy} className="button-primary">
            {busy ? "Applying..." : "Apply"}
          </button>
        </div>
      </div>
    </div>
  );
}
