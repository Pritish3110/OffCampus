const STATUS_STYLES = {
  Applied: "border border-emerald-700/40 bg-emerald-950/60 text-emerald-300",
  Pending: "border border-amber-700/40 bg-amber-950/60 text-amber-300",
  "Not Applied": "border border-[#333333] bg-[#181818] text-white/60",
  Skipped: "border border-[#3a3a3a] bg-[#151515] text-white/60",
  Failed: "border border-red-900/50 bg-red-950/40 text-red-300",
  "In Review": "border border-[#3a3a3a] bg-[#151515] text-white/80",
  Rejected: "border border-red-900/50 bg-red-950/40 text-red-300"
};

export default function StatusBadge({ status }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold ${
        STATUS_STYLES[status] || STATUS_STYLES["Not Applied"]
      }`}
    >
      {status}
    </span>
  );
}
