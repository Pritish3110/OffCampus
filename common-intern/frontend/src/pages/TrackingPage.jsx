import { useEffect, useState } from "react";
import {
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";
import { fetchJobs, fetchStatus, fetchTimeline, queueScrape } from "../api/client";
import CategoryBadge from "../components/CategoryBadge";
import LoadingSpinner from "../components/LoadingSpinner";
import PageSkeleton from "../components/PageSkeleton";
import StatusBadge from "../components/StatusBadge";
import { useToast } from "../components/ToastProvider";

const pieColors = {
  Applied: "#16a34a",
  Pending: "#ca8a04",
  "Manual Apply Required": "#ea580c",
  "Manual Required": "#ea580c",
  "In Review": "#0891b2",
  Interview: "#2563eb",
  Offer: "#7c3aed",
  Rejected: "#dc2626",
  Failed: "#b91c1c",
  Skipped: "#64748b"
};

const statusFilters = ["All", "Applied", "Pending", "Manual Required", "Manual Apply Required", "In Review", "Interview", "Offer", "Rejected", "Failed", "Skipped", "Not Applied"];
const categoryFilters = ["All", "Easy Apply", "Manual Apply"];

function MetricCard({ label, value }) {
  return (
    <div className="surface-card p-5">
      <p className="section-kicker">{label}</p>
      <p className="mt-4 text-3xl font-semibold">{value}</p>
    </div>
  );
}

export default function TrackingPage() {
  const [statusData, setStatusData] = useState(null);
  const [timeline, setTimeline] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [queueingScan, setQueueingScan] = useState(false);
  const [statusFilter, setStatusFilter] = useState("All");
  const [categoryFilter, setCategoryFilter] = useState("All");
  const { pushToast } = useToast();

  const loadTracking = async () => {
    setLoading(true);
    try {
      const [statusResponse, timelineResponse, jobsResponse] = await Promise.all([
        fetchStatus(),
        fetchTimeline(),
        fetchJobs()
      ]);
      setStatusData(statusResponse);
      setTimeline(timelineResponse);
      setJobs(jobsResponse.items);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTracking();
  }, []);

  if (loading && !statusData) {
    return <PageSkeleton cards={6} rows={4} />;
  }

  const pieData = [
    { name: "Applied", value: statusData?.counts.applied || 0 },
    { name: "Pending", value: statusData?.counts.pending || 0 },
    { name: "Manual Required", value: statusData?.counts.manual_required || 0 },
    { name: "In Review", value: statusData?.counts.in_review || 0 },
    { name: "Interview", value: statusData?.counts.interview || 0 },
    { name: "Offer", value: statusData?.counts.offer || 0 },
    { name: "Rejected", value: statusData?.counts.rejected || 0 },
    { name: "Failed", value: statusData?.counts.failed || 0 },
    { name: "Skipped", value: statusData?.counts.skipped || 0 }
  ].filter((item) => item.value > 0);

  const filteredJobs = jobs.filter((job) => {
    const statusMatch = statusFilter === "All" || job.status === statusFilter;
    const categoryMatch = categoryFilter === "All" || job.category === categoryFilter;
    return statusMatch && categoryMatch;
  });

  const handleScanJobs = async () => {
    setQueueingScan(true);
    try {
      const response = await queueScrape({});
      pushToast(response.message || "Scraping started.", "INFO");
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to start scraping.", "ERROR");
    } finally {
      setQueueingScan(false);
    }
  };

  return (
    <div className="page-shell">
      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-6">
        <MetricCard label="Jobs Scraped" value={statusData?.counts.total_jobs || 0} />
        <MetricCard label="Easy Apply" value={statusData?.counts.easy_apply_jobs || 0} />
        <MetricCard label="Manual Apply" value={statusData?.counts.manual_apply_jobs || 0} />
        <MetricCard label="Interview" value={statusData?.counts.interview || 0} />
        <MetricCard label="Offer" value={statusData?.counts.offer || 0} />
        <MetricCard label="Rejected" value={statusData?.counts.rejected || 0} />
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.15fr_0.85fr]">
        <div className="surface-card p-5">
          <p className="section-kicker">Timeline Graph</p>
          <h2 className="section-title mt-2">Applications over time</h2>
          <div className="mt-6 h-[320px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={timeline}>
                <XAxis dataKey="label" stroke="var(--text-tertiary)" />
                <YAxis stroke="var(--text-tertiary)" />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="applied" stroke="#16a34a" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="in_review" stroke="#0891b2" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="interview" stroke="#2563eb" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="offer" stroke="#7c3aed" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="rejected" stroke="#dc2626" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="surface-card p-5">
          <p className="section-kicker">Status Distribution</p>
          <h2 className="section-title mt-2">Outcome breakdown</h2>
          <div className="mt-6 h-[320px]">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" outerRadius={100} innerRadius={60}>
                  {pieData.map((entry) => (
                    <Cell key={entry.name} fill={pieColors[entry.name] || "#64748b"} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>

      <section className="surface-card p-5">
        <div className="flex flex-wrap gap-2">
          {categoryFilters.map((filter) => (
            <button
              key={filter}
              type="button"
              onClick={() => setCategoryFilter(filter)}
              className={`theme-pill rounded-xl px-4 py-2 text-sm ${categoryFilter === filter ? "is-active" : ""}`}
            >
              {filter}
            </button>
          ))}
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {statusFilters.map((filter) => (
            <button
              key={filter}
              type="button"
              onClick={() => setStatusFilter(filter)}
              className={`theme-pill rounded-xl px-4 py-2 text-sm ${statusFilter === filter ? "is-active" : ""}`}
            >
              {filter}
            </button>
          ))}
        </div>
      </section>

      <section className="surface-card overflow-hidden">
        <div className="border-b border-[color:var(--border)] px-5 py-4">
          <p className="section-kicker">Tracking Table</p>
          <h2 className="section-title mt-2">Applications and statuses</h2>
        </div>

        <div className="overflow-x-auto">
          <table className="table-shell">
            <thead>
              <tr>
                <th>Job</th>
                <th>Company</th>
                <th>Category</th>
                <th className="status-cell">Status</th>
                <th>Date Applied</th>
              </tr>
            </thead>
            <tbody>
              {filteredJobs.map((job) => (
                <tr key={job.id}>
                  <td>{job.title}</td>
                  <td className="muted-text">{job.company}</td>
                  <td><CategoryBadge category={job.category} /></td>
                  <td className="status-cell"><StatusBadge status={job.status} /></td>
                  <td className="muted-text">
                    {job.applied_date ? new Date(job.applied_date).toLocaleDateString() : "Not applied"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {filteredJobs.length === 0 ? (
          <div className="empty-state m-5 px-4 py-8 text-sm">
            <p>No jobs found. Try adjusting your search.</p>
            <button type="button" onClick={handleScanJobs} disabled={queueingScan} className="button-primary">
              {queueingScan ? <LoadingSpinner label="Starting scan..." /> : "Scan Jobs"}
            </button>
          </div>
        ) : null}
      </section>
    </div>
  );
}
