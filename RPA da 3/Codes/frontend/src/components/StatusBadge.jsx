const STATUS_STYLES = {
  Applied: "border border-emerald-500/30 bg-emerald-500/15 text-emerald-500",
  Pending: "border border-amber-500/30 bg-amber-500/15 text-amber-500",
  "Not Applied": "border border-slate-400/25 bg-slate-500/10 text-slate-400",
  Skipped: "border border-slate-500/30 bg-slate-500/15 text-slate-400",
  Failed: "border border-red-500/30 bg-red-500/15 text-red-500",
  "Manual Apply Required": "border border-orange-500/30 bg-orange-500/15 text-orange-500",
  "Manual Required": "border border-orange-500/30 bg-orange-500/15 text-orange-500",
  "In Review": "border border-cyan-500/30 bg-cyan-500/15 text-cyan-500",
  Rejected: "border border-red-500/30 bg-red-500/15 text-red-500",
  Interview: "border border-blue-500/30 bg-blue-500/15 text-blue-500",
  Offer: "border border-violet-500/30 bg-violet-500/15 text-violet-500"
};

export default function StatusBadge({ status }) {
  return (
    <span
      className={`inline-flex min-h-[28px] items-center rounded-full px-3 py-1 text-xs font-semibold tracking-[0.01em] ${
        STATUS_STYLES[status] || STATUS_STYLES["Not Applied"]
      }`}
    >
      {status}
    </span>
  );
}
