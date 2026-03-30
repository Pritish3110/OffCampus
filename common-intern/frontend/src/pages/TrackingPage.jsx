import { useEffect, useMemo, useState } from "react";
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
import { JOB_STATUS_FILTERS, getStatusChartColor } from "../utils/statusTheme";

function MetricCard({ label, value, accent }) {
  return (
    <div className="surface-card p-5">
      <div className="flex items-center justify-between gap-3">
        <p className="section-label">{label}</p>
        <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: accent }} />
      </div>
      <p className="mt-4 text-3xl font-semibold text-primary">{value}</p>
    </div>
  );
}

export default function TrackingPage() {
  const [statusData, setStatusData] = useState(null);
  const [timeline, setTimeline] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("All");
  const [sortBy, setSortBy] = useState("newest");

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

  const pieData = [
    { name: "Applied", value: statusData?.counts.applied || 0 },
    { name: "Pending", value: statusData?.counts.pending || 0 },
    { name: "Manual Apply Required", value: statusData?.counts.manual_required || 0 },
    { name: "Interview", value: statusData?.counts.interview || 0 },
    { name: "Offer", value: statusData?.counts.offer || 0 },
    { name: "Rejected", value: statusData?.counts.rejected || 0 },
    { name: "Skipped", value: statusData?.counts.skipped || 0 },
    { name: "Failed", value: statusData?.counts.failed || 0 }
  ].filter((item) => item.value > 0);

  const filteredJobs = useMemo(() => {
    const nextJobs = jobs.filter((job) => statusFilter === "All" || job.status === statusFilter);

    return [...nextJobs].sort((left, right) => {
      const leftDate = left.applied_date ? new Date(left.applied_date).getTime() : 0;
      const rightDate = right.applied_date ? new Date(right.applied_date).getTime() : 0;

      if (sortBy === "oldest") {
        return leftDate - rightDate;
      }

      if (sortBy === "status") {
        return left.status.localeCompare(right.status);
      }

      return rightDate - leftDate;
    });
  }, [jobs, sortBy, statusFilter]);

  if (loading && !statusData) {
    return (
      <div className="surface-card flex items-center justify-center p-8">
        <LoadingSpinner label="Loading tracking..." />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Jobs Scraped" value={statusData?.counts.total_jobs || 0} accent={getStatusChartColor("Not Applied")} />
        <MetricCard label="Applied" value={statusData?.counts.applied || 0} accent={getStatusChartColor("Applied")} />
        <MetricCard label="Interview" value={statusData?.counts.interview || 0} accent={getStatusChartColor("Interview")} />
        <MetricCard label="Offer" value={statusData?.counts.offer || 0} accent={getStatusChartColor("Offer")} />
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.15fr_0.85fr]">
        <div className="surface-card p-5">
          <p className="section-label">Timeline graph</p>
          <h2 className="mt-2 text-lg font-semibold text-primary">Applications per day</h2>
          <div className="mt-6 h-[320px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={timeline}>
                <XAxis dataKey="label" stroke="var(--text-secondary)" />
                <YAxis stroke="var(--text-secondary)" />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="applied" stroke={getStatusChartColor("Applied")} strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="in_review" stroke={getStatusChartColor("In Review")} strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="interview" stroke={getStatusChartColor("Interview")} strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="offer" stroke={getStatusChartColor("Offer")} strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="rejected" stroke={getStatusChartColor("Rejected")} strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="space-y-6">
          <div className="surface-card p-5">
            <p className="section-label">Status distribution</p>
            <h2 className="mt-2 text-lg font-semibold text-primary">Outcome breakdown</h2>
            <div className="mt-6 h-[320px]">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={pieData} dataKey="value" nameKey="name" outerRadius={100} innerRadius={60}>
                    {pieData.map((entry) => (
                      <Cell key={entry.name} fill={getStatusChartColor(entry.name)} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="surface-card p-5">
            <p className="section-label">Status timeline</p>
            <h2 className="mt-2 text-lg font-semibold text-primary">Latest activity</h2>
            <div className="mt-4 space-y-3">
              {statusData?.applications?.length ? (
                statusData.applications.slice(0, 6).map((application) => {
                  const job = jobs.find((item) => item.id === application.job_id);
                  return (
                    <div key={application.id} className="surface-muted px-4 py-3">
                      <div className="flex items-center justify-between gap-3">
                        <p className="text-sm font-medium text-primary">{job?.title || "LinkedIn application"}</p>
                        <StatusBadge status={application.status} />
                      </div>
                      <p className="mt-2 text-xs text-secondary">
                        {new Date(application.timestamp).toLocaleString()}
                      </p>
                    </div>
                  );
                })
              ) : (
                <div className="surface-dashed px-4 py-6 text-sm text-secondary">
                  Status updates will appear here after applications or email scans run.
                </div>
              )}
            </div>
          </div>
        </div>
      </section>

      <section className="surface-card overflow-hidden">
        <div className="border-b border-[color:var(--border)] px-5 py-4">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <p className="section-label">Tracking table</p>
              <h2 className="mt-2 text-lg font-semibold text-primary">Applications and statuses</h2>
            </div>
            <div className="flex flex-wrap gap-3">
              <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="input-shell min-w-[220px]">
                {JOB_STATUS_FILTERS.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
              <select value={sortBy} onChange={(event) => setSortBy(event.target.value)} className="input-shell min-w-[180px]">
                <option value="newest">Newest first</option>
                <option value="oldest">Oldest first</option>
                <option value="status">Sort by status</option>
              </select>
            </div>
          </div>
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
              {filteredJobs.map((job) => (
                <tr key={job.id}>
                  <td className="text-primary">{job.title}</td>
                  <td className="text-secondary">{job.company}</td>
                  <td><StatusBadge status={job.status} /></td>
                  <td className="text-secondary">
                    {job.applied_date ? new Date(job.applied_date).toLocaleDateString() : "Not applied"}
                  </td>
                </tr>
              ))}
              {filteredJobs.length === 0 ? (
                <tr>
                  <td colSpan="4" className="text-center text-secondary">No jobs match the selected filters.</td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
