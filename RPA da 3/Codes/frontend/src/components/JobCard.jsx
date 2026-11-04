import { Bookmark, ExternalLink, PlayCircle } from "lucide-react";
import CategoryBadge from "./CategoryBadge";
import StatusBadge from "./StatusBadge";

export default function JobCard({ job, onApply, onBookmark, onOpenDetails, busy }) {
  const feasibility = job.feasibility || job.apply_mode || "manual";
  const requiresManualFlow = job.category === "Manual Apply" || feasibility !== "easy_apply";
  const percentage = job.match_percentage ?? (job.relevance_score != null ? Math.round(job.relevance_score * 100) : null);
  const scoreLabel = percentage != null ? `${percentage}% match` : null;

  return (
    <article className="interactive-card surface-card m-0 flex h-full flex-col justify-between p-5">
      <div>
        <div className="flex items-start justify-between gap-4">
          <div>
            <h3 className="section-title">{job.title}</h3>
            <p className="mt-1 text-sm muted-text">{job.company}</p>
            <p className="mt-2 text-sm muted-text">
              {[job.location, job.platform, job.posted_label].filter(Boolean).join(" • ")}
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <CategoryBadge category={job.category} />
              <StatusBadge status={job.status} />
              {scoreLabel ? <span className="tag-pill">{scoreLabel}</span> : null}
            </div>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap gap-2">
          <button type="button" onClick={() => onApply(job)} disabled={busy} className="button-primary">
            <PlayCircle size={16} />
            {busy ? "Processing..." : requiresManualFlow ? "Continue" : "Apply"}
          </button>

          <button type="button" onClick={() => onOpenDetails(job)} className="button-secondary">
            <ExternalLink size={16} />
            Details
          </button>

          <button
            type="button"
            onClick={() => onBookmark(job)}
            className={`button-secondary ${job.bookmarked ? "is-active" : ""}`}
          >
            <Bookmark size={16} fill={job.bookmarked ? "currentColor" : "none"} />
            Bookmark
          </button>
        </div>
      </div>
    </article>
  );
}
