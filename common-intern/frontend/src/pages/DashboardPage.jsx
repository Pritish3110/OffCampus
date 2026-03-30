import { useEffect, useState } from "react";
import { Download, MailSearch, RefreshCw, SearchCheck } from "lucide-react";
import { fetchExportPreview, fetchLogs, fetchProfile, fetchStatus, queueScrape, scanEmailInbox, updateProfile } from "../api/client";
import LoadingSpinner from "../components/LoadingSpinner";
import LogPanel from "../components/LogPanel";
import { useToast } from "../components/ToastProvider";
import { getStatusChartColor } from "../utils/statusTheme";

function MetricCard({ label, value, hint, accent }) {
  return (
    <div className="surface-card p-5">
      <div className="flex items-center justify-between gap-3">
        <p className="section-label">{label}</p>
        <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: accent }} />
      </div>
      <p className="mt-4 text-4xl font-semibold text-primary">{value}</p>
      <p className="mt-2 text-sm text-secondary">{hint}</p>
    </div>
  );
}

function TaskList({ tasks }) {
  return (
    <section className="surface-card p-5">
      <p className="section-label">Background tasks</p>
      <h2 className="mt-2 text-lg font-semibold text-primary">Worker activity</h2>
      <div className="mt-4 space-y-3">
        {tasks.length === 0 ? (
          <div className="surface-dashed px-4 py-6 text-sm text-secondary">
            No tasks have run yet.
          </div>
        ) : (
          tasks.map((task) => (
            <div key={task.id} className="surface-muted px-4 py-3">
              <div className="flex items-center justify-between gap-3">
                <span className="text-sm font-medium text-primary">{task.task_type}</span>
                <span className="section-label">{task.status}</span>
              </div>
              <p className="mt-2 text-sm text-secondary">{task.detail || "No detail available."}</p>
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
          <p className="section-label">Export</p>
          <h2 className="mt-2 text-lg font-semibold text-primary">Saved job files</h2>
        </div>
        <Download size={18} className="text-secondary" />
      </div>

      <div className="mt-4 space-y-4 surface-muted p-4">
        <div>
          <p className="section-label">Text path</p>
          <p className="mt-1 text-sm text-secondary">{preview?.text_path || "Not generated yet"}</p>
        </div>
        <div>
          <p className="section-label">JSON path</p>
          <p className="mt-1 text-sm text-secondary">{preview?.json_path || "Not generated yet"}</p>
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
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [queueing, setQueueing] = useState(false);
  const [scanningEmail, setScanningEmail] = useState(false);
  const { pushToast } = useToast();

  const loadDashboard = async () => {
    setLoading(true);
    try {
      const [statusResponse, logsResponse, previewResponse, profileResponse] = await Promise.all([
        fetchStatus(),
        fetchLogs(),
        fetchExportPreview(),
        fetchProfile()
      ]);
      setStatusData(statusResponse);
      setLogs(logsResponse);
      setPreview(previewResponse);
      setProfile(profileResponse);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
    const timer = window.setInterval(loadDashboard, 12000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!profile?.email_auto_scan_enabled) {
      return undefined;
    }

    const timer = window.setInterval(async () => {
      if (scanningEmail) {
        return;
      }
      setScanningEmail(true);
      try {
        const response = await scanEmailInbox();
        if (response.updates > 0) {
          pushToast("Email scan complete", "INFO");
        }
        await loadDashboard();
      } catch (error) {
        pushToast(error.response?.data?.detail || "Email scan failed", "ERROR");
      } finally {
        setScanningEmail(false);
      }
    }, 90000);

    return () => window.clearInterval(timer);
  }, [profile?.email_auto_scan_enabled, scanningEmail]);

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

  const startEmailScan = async (silent = false) => {
    if (scanningEmail) {
      return;
    }

    setScanningEmail(true);
    try {
      const response = await scanEmailInbox();
      if (!silent || response.updates > 0) {
        pushToast("Email scan complete", "INFO");
      }
      await loadDashboard();
    } catch (error) {
      pushToast(error.response?.data?.detail || "Email scan failed", "ERROR");
    } finally {
      setScanningEmail(false);
    }
  };

  const toggleAutoScan = async () => {
    if (!profile) {
      return;
    }

    try {
      const updatedProfile = await updateProfile({
        email_auto_scan_enabled: !profile.email_auto_scan_enabled
      });
      setProfile(updatedProfile);
      pushToast(updatedProfile.email_auto_scan_enabled ? "Auto Scan enabled" : "Auto Scan disabled", "INFO");
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to update email scan setting", "ERROR");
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
            <p className="section-label">Overview</p>
            <h1 className="mt-2 page-title">Automation overview</h1>
            <p className="mt-2 max-w-2xl text-sm text-secondary">
              Queue headless LinkedIn scraping, monitor task health, scan Gmail for updates, and review exported files without leaving the dashboard.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={startScrape} disabled={queueing} className="button-primary">
              <SearchCheck size={16} />
              {queueing ? "Starting..." : "Scrape jobs"}
            </button>
            <button type="button" onClick={() => startEmailScan(false)} disabled={scanningEmail} className="button-secondary">
              <MailSearch size={16} />
              {scanningEmail ? "Scanning..." : "Scan My Email"}
            </button>
            <button type="button" onClick={loadDashboard} className="button-secondary">
              <RefreshCw size={16} />
              Refresh
            </button>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={toggleAutoScan}
            className={`button-secondary ${profile?.email_auto_scan_enabled ? "border-[color:var(--text-primary)] bg-[color:var(--text-primary)] text-[color:var(--bg)]" : ""}`}
          >
            Auto Scan {profile?.email_auto_scan_enabled ? "On" : "Off"}
          </button>
          <p className="text-sm text-secondary">
            Gmail scanning checks LinkedIn application emails and updates statuses like Interview, Offer, and Rejected.
          </p>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Jobs Scraped" value={statusData?.counts.total_jobs || 0} hint="Jobs synced to file and database." accent={getStatusChartColor("Not Applied")} />
        <MetricCard label="Applied" value={statusData?.counts.applied || 0} hint="Successful Easy Apply submissions." accent={getStatusChartColor("Applied")} />
        <MetricCard label="Pending" value={statusData?.counts.pending || 0} hint="Waiting on follow-up answers." accent={getStatusChartColor("Pending")} />
        <MetricCard label="Manual Required" value={statusData?.counts.manual_required || 0} hint="Jobs that need LinkedIn continuation." accent={getStatusChartColor("Manual Apply Required")} />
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
