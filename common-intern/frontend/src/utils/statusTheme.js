export const STATUS_THEME = {
  Applied: {
    badge: "border border-emerald-500/30 bg-emerald-500/12 text-emerald-400",
    chart: "#22c55e"
  },
  Pending: {
    badge: "border border-amber-500/30 bg-amber-500/12 text-amber-400",
    chart: "#facc15"
  },
  "Not Applied": {
    badge: "border border-[color:var(--border)] bg-[color:var(--panel)] text-[color:var(--text-secondary)]",
    chart: "#9ca3af"
  },
  Skipped: {
    badge: "border border-zinc-500/30 bg-zinc-500/10 text-zinc-400",
    chart: "#71717a"
  },
  Failed: {
    badge: "border border-red-500/30 bg-red-500/10 text-red-400",
    chart: "#ef4444"
  },
  "Manual Apply Required": {
    badge: "border border-orange-500/30 bg-orange-500/10 text-orange-400",
    chart: "#f97316"
  },
  "In Review": {
    badge: "border border-slate-500/30 bg-slate-500/10 text-slate-300",
    chart: "#94a3b8"
  },
  Rejected: {
    badge: "border border-red-500/30 bg-red-500/10 text-red-400",
    chart: "#dc2626"
  },
  Interview: {
    badge: "border border-blue-500/30 bg-blue-500/10 text-blue-400",
    chart: "#3b82f6"
  },
  Offer: {
    badge: "border border-violet-500/30 bg-violet-500/10 text-violet-400",
    chart: "#8b5cf6"
  }
};

export const JOB_STATUS_FILTERS = [
  "All",
  "Applied",
  "Pending",
  "Manual Apply Required",
  "Interview",
  "Offer",
  "In Review",
  "Rejected",
  "Skipped",
  "Failed",
  "Not Applied"
];

export function getStatusTheme(status) {
  return STATUS_THEME[status] || STATUS_THEME["Not Applied"];
}

export function getStatusChartColor(status) {
  return getStatusTheme(status).chart;
}

export function compareStatusPriority(left, right) {
  const order = {
    Offer: 1,
    Interview: 2,
    "In Review": 3,
    Applied: 4,
    Pending: 5,
    "Manual Apply Required": 6,
    Failed: 7,
    Skipped: 8,
    "Not Applied": 9,
    Rejected: 10
  };
  return (order[left] || 99) - (order[right] || 99);
}
