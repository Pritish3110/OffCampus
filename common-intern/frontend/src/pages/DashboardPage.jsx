import { useEffect, useState } from "react";
import { Download, RefreshCw, SearchCheck } from "lucide-react";
import { fetchExportPreview, fetchLogs, fetchStatus, queueScrape } from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import LogPanel from "../components/LogPanel";
import { useToast } from "../components/ToastProvider";

function MetricCard({ label, value, hint }) {
  return (
    <div className="surface-card p-5">
      <p className="text-xs uppercase tracking-[0.18em] text-white/45">{label}</p>
      <p className="mt-4 text-4xl font-semibold text-white">{value}</p>
      <p className="mt-2 text-sm text-white/55">{hint}</p>
    </div>
  );
}

function TaskList({ tasks }) {
  return (
    <section className="surface-card p-5">
      <p className="text-xs uppercase tracking-[0.18em] text-white/45">Background tasks</p>
      <h2 className="mt-2 text-lg font-semibold text-white">Worker activity</h2>
      <div className="mt-4 space-y-3">
        {tasks.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[#222222] px-4 py-6 text-sm text-white/50">
            No tasks have run yet.
          </div>
        ) : (
          tasks.map((task) => (
            <div key={task.id} className="rounded-xl border border-[#222222] bg-[#0d0d0d] px-4 py-3">
              <div className="flex items-center justify-between gap-3">
                <span className="text-sm font-medium text-white">{task.task_type}</span>
                <span className="text-xs uppercase tracking-[0.16em] text-white/45">{task.status}</span>
              </div>
              <p className="mt-2 text-sm text-white/60">{task.detail || "No detail available."}</p>
            </div>
          ))
        )}
      </div>
    </section>
  );
}

function ExportPanel({ preview }) {
  const downloadText = () => {
    const blob = new Blob([preview?.raw_text || ""], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "job_links.txt";
    link.click();
    URL.revokeObjectURL(url);
  };

  const downloadJson = () => {
    const blob = new Blob([JSON.stringify(preview?.items || [], null, 2)], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "job_links.json";
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <section className="surface-card p-5">
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.18em] text-white/45">Export</p>
          <h2 className="mt-2 text-lg font-semibold text-white">Saved job files</h2>
        </div>
        <Download size={18} className="text-white/60" />
      </div>

      <div className="mt-4 space-y-4 rounded-xl border border-[#222222] bg-[#0d0d0d] p-4">
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-white/40">Text path</p>
          <p className="mt-1 text-sm text-white/70">{preview?.text_path || "Not generated yet"}</p>
        </div>
        <div>
          <p className="text-xs uppercase tracking-[0.16em] text-white/40">JSON path</p>
          <p className="mt-1 text-sm text-white/70">{preview?.json_path || "Not generated yet"}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={downloadText} className="button-secondary">
            Download TXT
          </button>
          <button type="button" onClick={downloadJson} className="button-secondary">
            Download JSON
          </button>
        </div>
      </div>
    </section>
  );
}

export default function DashboardPage() {
  const [statusData, setStatusData] = useState(null);
  const [logs, setLogs] = useState([]);
  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [queueing, setQueueing] = useState(false);
  const { pushToast } = useToast();

  const loadDashboard = async () => {
    setLoading(true);
    try {
      const [statusResponse, logsResponse, previewResponse] = await Promise.all([
        fetchStatus(),
        fetchLogs(),
        fetchExportPreview()
      ]);
      setStatusData(statusResponse);
      setLogs(logsResponse);
      setPreview(previewResponse);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
    const timer = window.setInterval(loadDashboard, 12000);
    return () => window.clearInterval(timer);
  }, []);

  const startScrape = async () => {
    setQueueing(true);
    try {
      const response = await queueScrape({});
      pushToast(response.message || "Scraping started", "INFO");
      await loadDashboard();
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to start scrape", "ERROR");
    } finally {
      setQueueing(false);
    }
  };

  if (loading && !statusData) {
    return (
      <div className="surface-card flex items-center justify-center p-8">
        <LoadingSpinner label="Loading dashboard..." />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <section className="surface-card p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-xs uppercase tracking-[0.18em] text-white/45">Overview</p>
            <h1 className="mt-2 text-3xl font-semibold text-white">Automation overview</h1>
            <p className="mt-2 max-w-2xl text-sm text-white/55">
              Queue headless LinkedIn scraping, monitor task health, and review exported files without leaving the dashboard.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={startScrape} disabled={queueing} className="button-primary">
              <SearchCheck size={16} />
              {queueing ? "Starting..." : "Scrape jobs"}
            </button>
            <button type="button" onClick={loadDashboard} className="button-secondary">
              <RefreshCw size={16} />
              Refresh
            </button>
          </div>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Jobs Scraped" value={statusData?.counts.total_jobs || 0} hint="Jobs synced to file and database." />
        <MetricCard label="Applied" value={statusData?.counts.applied || 0} hint="Successful Easy Apply submissions." />
        <MetricCard label="Pending" value={statusData?.counts.pending || 0} hint="Waiting on follow-up answers." />
        <MetricCard label="Skipped" value={statusData?.counts.skipped || 0} hint="Jobs without Easy Apply or skipped." />
      </section>

      <div className="grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
        <div className="space-y-6">
          <TaskList tasks={statusData?.tasks || []} />
          <ExportPanel preview={preview} />
        </div>
        <LogPanel logs={logs} />
      </div>
    </div>
  );
}
