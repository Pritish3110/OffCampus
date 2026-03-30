import { Bookmark, ExternalLink, PlayCircle } from "lucide-react";
import StatusBadge from "./StatusBadge";

export default function JobCard({ job, onApply, onBookmark, onOpenDetails, busy }) {
  return (
    <article className="surface-card m-0 flex h-full flex-col justify-between p-4 transition duration-150 hover:scale-[1.01]">
      <div>
        <div className="flex items-start justify-between gap-4">
          <div>
            <h3 className="text-lg font-semibold text-primary">{job.title}</h3>
            <p className="mt-1 text-sm text-secondary">{job.company}</p>
          </div>
          <StatusBadge status={job.status} />
        </div>

        <div className="mt-5 flex flex-wrap gap-2">
          <button type="button" onClick={() => onApply(job)} disabled={busy} className="button-primary">
            <PlayCircle size={16} />
            {busy ? "Applying..." : "Apply"}
          </button>

          <button type="button" onClick={() => onOpenDetails(job)} className="button-secondary">
            <ExternalLink size={16} />
            Details
          </button>

          <button
            type="button"
            onClick={() => onBookmark(job)}
            className={`button-secondary ${job.bookmarked ? "border-[color:var(--text-primary)] bg-[color:var(--text-primary)] text-[color:var(--bg)]" : ""}`}
          >
            <Bookmark size={16} fill={job.bookmarked ? "currentColor" : "none"} />
            Bookmark
          </button>
        </div>
      </div>
    </article>
  );
}
