import { ArrowUpRight, X } from "lucide-react";
import StatusBadge from "./StatusBadge";

export default function ManualApplyModal({ job, onClose }) {
  if (!job) {
    return null;
  }

  const handleContinue = () => {
    window.open(job.link, "_blank", "noopener,noreferrer");
    onClose();
  };

  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-black/70 px-4">
      <div className="surface-card w-full max-w-lg p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="section-label">Manual application</p>
            <h2 className="mt-2 text-2xl font-semibold text-primary">{job.title}</h2>
            <p className="mt-1 text-sm text-secondary">{job.company}</p>
          </div>
          <button type="button" onClick={onClose} className="button-secondary !p-2">
            <X size={18} />
          </button>
        </div>

        <div className="mt-6 space-y-4">
          <StatusBadge status={job.status} />
          <p className="text-sm leading-6 text-secondary">
            This job requires additional steps. Please proceed manually or provide required information.
          </p>
        </div>

        <div className="mt-6 flex flex-wrap justify-end gap-3">
          <button type="button" onClick={onClose} className="button-secondary">
            Cancel
          </button>
          <button type="button" onClick={handleContinue} className="button-primary">
            <ArrowUpRight size={16} />
            Continue Application
          </button>
        </div>
      </div>
    </div>
  );
}
