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
import { fetchJobs, fetchStatus, fetchTimeline } from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import StatusBadge from "../components/StatusBadge";

const pieColors = {
  Applied: "#4ade80",
  Pending: "#facc15",
  Skipped: "#737373",
  Failed: "#ef4444"
};

function MetricCard({ label, value }) {
  return (
    <div className="surface-card p-5">
      <p className="text-xs uppercase tracking-[0.18em] text-white/45">{label}</p>
      <p className="mt-4 text-3xl font-semibold text-white">{value}</p>
    </div>
  );
}

export default function TrackingPage() {
  const [statusData, setStatusData] = useState(null);
  const [timeline, setTimeline] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);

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
    return (
      <div className="surface-card flex items-center justify-center p-8">
        <LoadingSpinner label="Loading tracking..." />
      </div>
    );
  }

  const pieData = [
    { name: "Applied", value: statusData?.counts.applied || 0 },
    { name: "Pending", value: statusData?.counts.pending || 0 },
    { name: "Skipped", value: statusData?.counts.skipped || 0 },
    { name: "Failed", value: statusData?.counts.failed || 0 }
  ].filter((item) => item.value > 0);

  return (
    <div className="space-y-6">
      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Jobs Scraped" value={statusData?.counts.total_jobs || 0} />
        <MetricCard label="Applied" value={statusData?.counts.applied || 0} />
        <MetricCard label="Pending" value={statusData?.counts.pending || 0} />
        <MetricCard label="Skipped" value={statusData?.counts.skipped || 0} />
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.15fr_0.85fr]">
        <div className="surface-card p-5">
          <p className="text-xs uppercase tracking-[0.18em] text-white/45">Timeline Graph</p>
          <h2 className="mt-2 text-lg font-semibold text-white">Applications over time</h2>
          <div className="mt-6 h-[320px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={timeline}>
                <XAxis dataKey="label" stroke="#666666" />
                <YAxis stroke="#666666" />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="applied" stroke="#ffffff" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="in_review" stroke="#888888" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="rejected" stroke="#555555" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="surface-card p-5">
          <p className="text-xs uppercase tracking-[0.18em] text-white/45">Status Distribution</p>
          <h2 className="mt-2 text-lg font-semibold text-white">Outcome breakdown</h2>
          <div className="mt-6 h-[320px]">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" outerRadius={100} innerRadius={60}>
                  {pieData.map((entry) => (
                    <Cell key={entry.name} fill={pieColors[entry.name] || "#ffffff"} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>

      <section className="surface-card overflow-hidden">
        <div className="border-b border-[#222222] px-5 py-4">
          <p className="text-xs uppercase tracking-[0.18em] text-white/45">Tracking Table</p>
          <h2 className="mt-2 text-lg font-semibold text-white">Applications and statuses</h2>
        </div>

        <div className="overflow-x-auto">
          <table className="table-shell">
            <thead>
              <tr>
                <th>Job</th>
                <th>Company</th>
                <th>Status</th>
                <th>Date Applied</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.id}>
                  <td className="text-white">{job.title}</td>
                  <td className="text-white/60">{job.company}</td>
                  <td><StatusBadge status={job.status} /></td>
                  <td className="text-white/60">
                    {job.applied_date ? new Date(job.applied_date).toLocaleDateString() : "Not applied"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
