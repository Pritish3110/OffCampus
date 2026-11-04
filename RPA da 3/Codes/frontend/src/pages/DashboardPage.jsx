import { useEffect, useRef, useState } from "react";
import { Download, MailSearch, RefreshCw, SearchCheck } from "lucide-react";
import { Link } from "react-router-dom";
import {
  clearLogs,
  clearWorkerLogs,
  fetchExportPreview,
  fetchJobs,
  fetchLogs,
  fetchProfile,
  fetchStatus,
  queueApply,
  queueEmailScan,
  queueScrape,
  updateProfile
} from "../api/client";
import CategoryBadge from "../components/CategoryBadge";
import LoadingSpinner from "../components/LoadingSpinner";
import LogPanel from "../components/LogPanel";
import ManualApplyModal from "../components/ManualApplyModal";
import PageSkeleton from "../components/PageSkeleton";
import PendingQuestionsPanel from "../components/PendingQuestionsPanel";
import StatusBadge from "../components/StatusBadge";
import { useToast } from "../components/ToastProvider";

const jobTabs = [
  { id: "all", label: "All Jobs" },
  { id: "easy", label: "Easy Apply Jobs" },
  { id: "manual", label: "Manual Apply Jobs" }
];

function MetricCard({ label, value, hint }) {
  return (
    <div className="surface-card p-5">
      <p className="section-kicker">{label}</p>
      <p className="mt-4 text-4xl font-semibold">{value}</p>
      <p className="body-copy mt-2">{hint}</p>
    </div>
  );
}

function TaskList({ tasks, onClear, clearing = false }) {
  return (
    <section className="surface-card p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="section-kicker">Background Tasks</p>
          <h2 className="section-title mt-2">Worker activity</h2>
        </div>
        <button type="button" onClick={onClear} disabled={clearing || tasks.length === 0} className="button-secondary">
          {clearing ? "Clearing..." : "Clear Logs"}
        </button>
      </div>
      <div className="mt-4 max-h-[320px] space-y-3 overflow-y-auto scroll-smooth pr-1">
        {tasks.length === 0 ? (
          <div className="empty-state px-4 py-6 text-sm">No tasks have run yet.</div>
        ) : (
          tasks.map((task) => (
            <div key={task.id} className="panel-muted rounded-2xl px-4 py-3">
              <div className="flex items-center justify-between gap-3">
                <span className="text-sm font-medium">{task.task_type}</span>
                <span className="section-kicker">{task.status}</span>
              </div>
              <p className="body-copy mt-2">{task.detail || "No detail available."}</p>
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
          <p className="section-kicker">Export</p>
          <h2 className="section-title mt-2">Saved job files</h2>
        </div>
        <Download size={18} className="muted-icon" />
      </div>

      <div className="panel-muted mt-4 space-y-4 rounded-2xl p-4">
        <div>
          <p className="section-kicker">Text path</p>
          <p className="mt-1 text-sm muted-text">{preview?.text_path || "Not generated yet"}</p>
        </div>
        <div>
          <p className="section-kicker">JSON path</p>
          <p className="mt-1 text-sm muted-text">{preview?.json_path || "Not generated yet"}</p>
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

function JobPreview({ jobs, activeTab }) {
  const filteredJobs = jobs.filter((job) => {
    if (activeTab === "easy") {
      return job.category === "Easy Apply";
    }
    if (activeTab === "manual") {
      return job.category === "Manual Apply";
    }
    return true;
  });

  return (
    <section className="surface-card p-5">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="section-kicker">Job Segregation</p>
          <h2 className="section-title mt-2">Category-aware job queue</h2>
        </div>
        <span className="tag-pill">{filteredJobs.length} visible</span>
      </div>

      <div className="mt-5 overflow-x-auto">
        <table className="table-shell">
          <thead>
            <tr>
              <th>Job</th>
              <th>Company</th>
              <th>Category</th>
              <th>Status</th>
              <th>Link</th>
            </tr>
          </thead>
          <tbody>
            {filteredJobs.slice(0, 8).map((job) => (
              <tr key={job.id}>
                <td>{job.title}</td>
                <td className="muted-text">{job.company}</td>
                <td><CategoryBadge category={job.category} /></td>
                <td><StatusBadge status={job.status} /></td>
                <td>
                  <a href={job.link} target="_blank" rel="noreferrer" className="text-sm font-medium underline underline-offset-4">
                    Open
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {filteredJobs.length === 0 ? (
          <div className="empty-state mt-4 px-4 py-6 text-sm">No jobs match this category yet.</div>
        ) : null}
      </div>

      <div className="mt-4">
        <Link to="/jobs" className="text-sm font-medium underline underline-offset-4">
          Open full jobs workspace
        </Link>
      </div>
    </section>
  );
}

function getMatchScore(job) {
  if (job.match_percentage != null) {
    return job.match_percentage;
  }
  if (job.relevance_score != null) {
    return Math.round(job.relevance_score * 100);
  }
  return null;
}

function requiresManualFlow(job) {
  const feasibility = job.feasibility || job.apply_mode || "manual";
  return job.category === "Manual Apply" || feasibility !== "easy_apply";
}

function RecommendationPreview({ jobs, profile, onApply, busyId }) {
  const hasResume = Boolean(profile?.resume_path);
  const rankedMatches = [...jobs]
    .filter((job) => getMatchScore(job) != null)
    .sort((left, right) => {
      const scoreDelta = (getMatchScore(right) || 0) - (getMatchScore(left) || 0);
      if (scoreDelta !== 0) {
        return scoreDelta;
      }
      return (right.posted_ts || 0) - (left.posted_ts || 0);
    });
  const bestMatch = hasResume ? rankedMatches[0] : null;
  const supportingMatches = hasResume ? rankedMatches.slice(1, 5) : [];

  return (
    <section className="surface-card p-5">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="section-kicker">Recommendations</p>
          <h2 className="section-title mt-2">Top resume matches</h2>
          <p className="body-copy mt-2">
            {profile?.suggested_search_query
              ? `Suggested query: ${profile.suggested_search_query}`
              : "Upload a resume and run a scrape to generate stronger recommendations."}
          </p>
        </div>
        <span className="tag-pill">{bestMatch ? `${rankedMatches.length} scored` : "0 scored"}</span>
      </div>

      {!bestMatch ? (
        <div className="empty-state mt-5 px-4 py-8 text-sm">
          <p>
            {hasResume
              ? "No scored matches are available yet. Run a fresh scrape to rank your latest jobs against the uploaded resume."
              : "No recommendations yet. Upload a resume and run a scan to generate resume-based matches."}
          </p>
        </div>
      ) : (
        <div className="mt-5 space-y-4">
          <div className="rounded-2xl border border-emerald-500/25 bg-[color:var(--panel-strong)] p-5 shadow-sm">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div>
                <p className="section-kicker">Best Match From Scraped Jobs</p>
                <h3 className="section-title mt-2">{bestMatch.title}</h3>
                <p className="mt-1 text-sm muted-text">{bestMatch.company}</p>
                <p className="mt-2 text-sm muted-text">
                  {[bestMatch.location, bestMatch.platform, bestMatch.posted_label].filter(Boolean).join(" • ")}
                </p>
                {bestMatch.manual_reason ? (
                  <p className="body-copy mt-3 max-w-2xl">{bestMatch.manual_reason}</p>
                ) : (
                  <p className="body-copy mt-3 max-w-2xl">
                    This is currently the strongest resume-to-job match from your scraped results.
                  </p>
                )}
              </div>
              <div className="flex flex-col gap-3 lg:items-end">
                <div className="flex flex-wrap gap-2 lg:justify-end">
                  <span className="tag-pill">{getMatchScore(bestMatch)}% match</span>
                  <CategoryBadge category={bestMatch.category} />
                  <StatusBadge status={bestMatch.status} />
                </div>
                <div className="flex flex-wrap gap-2 lg:justify-end">
                  <button
                    type="button"
                    onClick={() => onApply(bestMatch)}
                    disabled={busyId === bestMatch.id}
                    className="button-primary"
                  >
                    {busyId === bestMatch.id ? "Processing..." : requiresManualFlow(bestMatch) ? "Continue Apply" : "Apply Now"}
                  </button>
                  <a href={bestMatch.link} target="_blank" rel="noreferrer" className="button-secondary">
                    Open job
                  </a>
                </div>
              </div>
            </div>
          </div>

          {supportingMatches.length > 0 ? (
            <div className="grid gap-3">
              {supportingMatches.map((job) => (
                <div key={job.id} className="panel-muted flex flex-col gap-3 rounded-xl p-4 md:flex-row md:items-center md:justify-between">
                  <div>
                    <p className="text-sm font-semibold">{job.title}</p>
                    <p className="mt-1 text-sm muted-text">{job.company}</p>
                    <p className="mt-2 text-sm muted-text">{[job.location, job.posted_label].filter(Boolean).join(" • ")}</p>
                  </div>
                  <div className="flex flex-wrap gap-2 md:justify-end">
                    <span className="tag-pill">{getMatchScore(job)}% match</span>
                    <CategoryBadge category={job.category} />
                    <StatusBadge status={job.status} />
                  </div>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      )}
    </section>
  );
}

export default function DashboardPage() {
  const [statusData, setStatusData] = useState(null);
  const [logs, setLogs] = useState([]);
  const [preview, setPreview] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [queueing, setQueueing] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [savingAutoScan, setSavingAutoScan] = useState(false);
  const [clearingLogs, setClearingLogs] = useState(false);
  const [clearingWorkerLogs, setClearingWorkerLogs] = useState(false);
  const [activeJobId, setActiveJobId] = useState(null);
  const [activeTab, setActiveTab] = useState("all");
  const [manualJob, setManualJob] = useState(null);
  const seenLogIds = useRef(new Set());
  const hydratedLogs = useRef(false);
  const { pushToast } = useToast();

  const handleLogToasts = (nextLogs) => {
    if (!hydratedLogs.current) {
      nextLogs.forEach((log) => seenLogIds.current.add(log.id));
      hydratedLogs.current = true;
      return;
    }

    const freshLogs = nextLogs
      .filter((log) => !seenLogIds.current.has(log.id))
      .sort((left, right) => left.id - right.id);

    freshLogs.forEach((log) => {
      seenLogIds.current.add(log.id);
      if (log.type === "ERROR") {
        pushToast(log.message, "ERROR");
        return;
      }
      if (
        log.message.toLowerCase().includes("success") ||
        log.message.toLowerCase().includes("manual apply required") ||
        log.message.toLowerCase().includes("updated")
      ) {
        pushToast(log.message, log.type);
      }
    });
  };

  const loadDashboard = async ({ silent = false } = {}) => {
    if (!silent) {
      setLoading(true);
    }

    try {
      const [statusResponse, logsResponse, previewResponse, jobsResponse, profileResponse] = await Promise.all([
        fetchStatus(),
        fetchLogs({ limit: 5 }),
        fetchExportPreview(),
        fetchJobs(),
        fetchProfile()
      ]);
      setStatusData(statusResponse);
      setLogs(logsResponse);
      setPreview(previewResponse);
      setJobs(jobsResponse.items);
      setProfile(profileResponse);
      handleLogToasts(logsResponse);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
    const timer = window.setInterval(() => loadDashboard({ silent: true }), 12000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!profile?.email_scan_auto || !profile?.email_scan_enabled) {
      return undefined;
    }

    const timer = window.setInterval(() => {
      queueEmailScan().catch(() => undefined);
    }, 180000);

    return () => window.clearInterval(timer);
  }, [profile?.email_scan_auto, profile?.email_scan_enabled]);

  const startScrape = async () => {
    setQueueing(true);
    try {
      const response = await queueScrape({});
      pushToast(response.message || "Scraping started", "INFO");
      await loadDashboard({ silent: true });
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to start scrape", "ERROR");
    } finally {
      setQueueing(false);
    }
  };

  const startEmailScan = async ({ silent = false } = {}) => {
    if (!profile?.email_scan_enabled) {
      if (!silent) {
        pushToast("Enable email scanning and add your Gmail app password in Profile first.", "ERROR");
      }
      return;
    }

    setScanning(true);
    try {
      const response = await queueEmailScan();
      if (!silent) {
        pushToast(response.message || "Email scan started.", "INFO");
      }
      await loadDashboard({ silent: true });
    } catch (error) {
      if (!silent) {
        pushToast(error.response?.data?.detail || "Unable to start email scan.", "ERROR");
      }
    } finally {
      setScanning(false);
    }
  };

  const toggleAutoScan = async () => {
    if (!profile?.email_scan_enabled) {
      pushToast("Enable email scanning in Profile before turning on auto scan.", "ERROR");
      return;
    }

    setSavingAutoScan(true);
    try {
      const updatedProfile = await updateProfile({ email_scan_auto: !profile.email_scan_auto });
      setProfile(updatedProfile);
      pushToast(updatedProfile.email_scan_auto ? "Auto scan enabled." : "Auto scan disabled.", "INFO");
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to update auto scan setting.", "ERROR");
    } finally {
      setSavingAutoScan(false);
    }
  };

  const handleClearLogs = async () => {
    setClearingLogs(true);
    try {
      const response = await clearLogs();
      setLogs([]);
      seenLogIds.current = new Set();
      hydratedLogs.current = false;
      pushToast(response.message || "Logs cleared.", "INFO");
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to clear logs.", "ERROR");
    } finally {
      setClearingLogs(false);
    }
  };

  const handleClearWorkerLogs = async () => {
    setClearingWorkerLogs(true);
    try {
      const response = await clearWorkerLogs();
      setStatusData((current) => (
        current
          ? {
              ...current,
              tasks: []
            }
          : current
      ));
      pushToast(response.message || "Worker logs cleared.", "INFO");
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to clear worker logs.", "ERROR");
    } finally {
      setClearingWorkerLogs(false);
    }
  };

  const handleApply = async (job) => {
    if (requiresManualFlow(job)) {
      setManualJob(job);
      return;
    }

    setActiveJobId(job.id);
    try {
      const response = await queueApply(job.id);
      pushToast(response.message || "Application queued.", "INFO");
      await loadDashboard({ silent: true });
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to queue application.", "ERROR");
    } finally {
      setActiveJobId(null);
    }
  };

  const handleManualContinue = async () => {
    if (!manualJob) {
      return;
    }

    setActiveJobId(manualJob.id);
    try {
      window.open(manualJob.link, "_blank", "noopener,noreferrer");
      const response = await queueApply(manualJob.id);
      pushToast(response.message || "Manual application required.", "INFO");
      setManualJob(null);
      await loadDashboard({ silent: true });
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to mark job for manual apply.", "ERROR");
    } finally {
      setActiveJobId(null);
    }
  };

  if (loading && !statusData) {
    return <PageSkeleton cards={6} rows={3} />;
  }

  return (
    <div className="page-shell">
      <section className="surface-card p-5">
        <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
          <div>
            <p className="section-kicker">Overview</p>
            <h1 className="page-title mt-2">Automation overview</h1>
            <p className="body-copy mt-2 max-w-3xl">
              Scrape jobs, verify LinkedIn Easy Apply eligibility during automation, monitor manual-apply fallbacks,
              scan LinkedIn emails for status changes, and resume interrupted applications from one place.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={startScrape} disabled={queueing} className="button-primary">
              <SearchCheck size={16} />
              {queueing ? "Starting..." : "Scrape jobs"}
            </button>
            <button type="button" onClick={() => startEmailScan()} disabled={scanning} className="button-secondary">
              <MailSearch size={16} />
              {scanning ? "Scanning..." : "Scan My Email"}
            </button>
            <button type="button" onClick={toggleAutoScan} disabled={savingAutoScan} className="button-secondary">
              {savingAutoScan ? "Saving..." : profile?.email_scan_auto ? "Auto Scan ON" : "Auto Scan OFF"}
            </button>
            <button type="button" onClick={() => loadDashboard()} className="button-secondary">
              <RefreshCw size={16} />
              Refresh
            </button>
          </div>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-6">
        <MetricCard label="Jobs Scraped" value={statusData?.counts.total_jobs || 0} hint="Synced to file and database." />
        <MetricCard label="Easy Apply" value={statusData?.counts.easy_apply_jobs || 0} hint="Ready for automation." />
        <MetricCard label="Manual Apply" value={statusData?.counts.manual_apply_jobs || 0} hint="Needs external steps." />
        <MetricCard label="Applied" value={statusData?.counts.applied || 0} hint="Successful application submissions." />
        <MetricCard label="Pending" value={statusData?.counts.pending || 0} hint="Waiting for follow-up answers." />
        <MetricCard label="Offer" value={statusData?.counts.offer || 0} hint="Detected from email scanning." />
      </section>

      <section className="surface-card p-5">
        <div className="flex flex-wrap gap-2">
          {jobTabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`theme-pill rounded-xl px-4 py-2 text-sm font-medium ${activeTab === tab.id ? "is-active" : ""}`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </section>

      <RecommendationPreview jobs={jobs} profile={profile} onApply={handleApply} busyId={activeJobId} />

      <JobPreview jobs={jobs} activeTab={activeTab} />

      <PendingQuestionsPanel
        questions={statusData?.pending_questions || []}
        onSubmitted={() => loadDashboard({ silent: true })}
        pushToast={pushToast}
      />

      <div className="grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
        <div className="space-y-6">
          <TaskList tasks={statusData?.tasks || []} onClear={handleClearWorkerLogs} clearing={clearingWorkerLogs} />
          <ExportPanel preview={preview} />
        </div>
        <LogPanel logs={logs} onClear={handleClearLogs} clearing={clearingLogs} />
      </div>

      <ManualApplyModal
        job={manualJob}
        busy={manualJob ? activeJobId === manualJob.id : false}
        onCancel={() => setManualJob(null)}
        onContinue={handleManualContinue}
      />
    </div>
  );
}
