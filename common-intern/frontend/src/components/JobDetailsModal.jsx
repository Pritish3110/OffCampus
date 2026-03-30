import { ExternalLink, X } from "lucide-react";
import StatusBadge from "./StatusBadge";

export default function JobDetailsModal({ job, onClose, onApply }) {
  if (!job) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 px-4">
      <div className="surface-card w-full max-w-2xl p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs uppercase tracking-[0.18em] text-white/45">Job Details</p>
            <h2 className="mt-2 text-2xl font-semibold text-white">{job.title}</h2>
            <p className="mt-1 text-sm text-white/60">{job.company}</p>
          </div>

          <button type="button" onClick={onClose} className="rounded-xl border border-[#222222] bg-[#111111] p-2 text-white">
            <X size={18} />
          </button>
        </div>

        <div className="mt-6 grid gap-4 rounded-xl border border-[#222222] bg-[#0d0d0d] p-4 sm:grid-cols-2">
          <div>
            <p className="text-xs uppercase tracking-[0.16em] text-white/40">Title</p>
            <p className="mt-2 text-sm text-white">{job.title}</p>
          </div>
          <div>
            <p className="text-xs uppercase tracking-[0.16em] text-white/40">Company</p>
            <p className="mt-2 text-sm text-white">{job.company}</p>
          </div>
          <div>
            <p className="text-xs uppercase tracking-[0.16em] text-white/40">Status</p>
            <div className="mt-2">
              <StatusBadge status={job.status} />
            </div>
          </div>
          <div>
            <p className="text-xs uppercase tracking-[0.16em] text-white/40">Applied Date</p>
            <p className="mt-2 text-sm text-white">{job.applied_date ? new Date(job.applied_date).toLocaleString() : "Not applied yet"}</p>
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

          <button type="button" onClick={() => onApply(job)} className="button-primary">
            Apply
          </button>
        </div>
      </div>
    </div>
  );
}
