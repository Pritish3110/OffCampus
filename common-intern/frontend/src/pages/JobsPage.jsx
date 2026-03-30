import { useEffect, useMemo, useState } from "react";
import { Filter, RefreshCw } from "lucide-react";
import { fetchJob, fetchJobs, fetchStatus, queueApply, submitPendingAnswers, toggleBookmark } from "../api/client";
import JobCard from "../components/JobCard";
import JobDetailsModal from "../components/JobDetailsModal";
import LoadingSpinner from "../components/LoadingSpinner";
import ManualApplyModal from "../components/ManualApplyModal";
import PendingQuestionsModal from "../components/PendingQuestionsModal";
import { useToast } from "../components/ToastProvider";
import { JOB_STATUS_FILTERS } from "../utils/statusTheme";

function sleep(milliseconds) {
  return new Promise((resolve) => window.setTimeout(resolve, milliseconds));
}

export default function JobsPage() {
  const [jobs, setJobs] = useState([]);
  const [statusData, setStatusData] = useState(null);
  const [statusFilter, setStatusFilter] = useState("All");
  const [search, setSearch] = useState("");
  const [bookmarkedOnly, setBookmarkedOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [activeIds, setActiveIds] = useState([]);
  const [selectedJob, setSelectedJob] = useState(null);
  const [manualJob, setManualJob] = useState(null);
  const [pendingPromptGroup, setPendingPromptGroup] = useState(null);
  const [submittingAnswers, setSubmittingAnswers] = useState(false);
  const [lastPromptApplicationId, setLastPromptApplicationId] = useState(null);
  const { pushToast } = useToast();

  const loadJobs = async () => {
    setLoading(true);
    try {
      const [jobsResponse, statusResponse] = await Promise.all([
        fetchJobs(),
        fetchStatus()
      ]);
      setJobs(jobsResponse.items);
      setStatusData(statusResponse);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
    const timer = window.setInterval(loadJobs, 12000);
    return () => window.clearInterval(timer);
  }, []);

  const groupedPrompt = useMemo(() => {
    if (!statusData?.pending_questions?.length) {
      return null;
    }

    const firstQuestion = statusData.pending_questions[0];
    const application = statusData.applications.find((item) => item.id === firstQuestion.application_id);
    const job = jobs.find((item) => item.id === application?.job_id);

    return {
      applicationId: firstQuestion.application_id,
      jobTitle: job?.title || "LinkedIn Application",
      questions: statusData.pending_questions.filter((item) => item.application_id === firstQuestion.application_id)
    };
  }, [jobs, statusData]);

  useEffect(() => {
    if (!groupedPrompt) {
      return;
    }

    if (groupedPrompt.applicationId !== lastPromptApplicationId) {
      setPendingPromptGroup(groupedPrompt);
      setLastPromptApplicationId(groupedPrompt.applicationId);
      pushToast("Manual input required", "WARN");
    }
  }, [groupedPrompt, lastPromptApplicationId]);

  const updateJobInState = (updatedJob) => {
    setJobs((current) => current.map((job) => (job.id === updatedJob.id ? updatedJob : job)));
    setSelectedJob((current) => (current?.id === updatedJob.id ? updatedJob : current));
  };

  const monitorApplication = async (job) => {
    for (let attempt = 0; attempt < 12; attempt += 1) {
      await sleep(2500);

      const [jobResponse, statusResponse] = await Promise.all([
        fetchJob(job.id),
        fetchStatus()
      ]);

      updateJobInState(jobResponse);
      setStatusData(statusResponse);

      if (jobResponse.status === "Applied") {
        pushToast("Application submitted", "SUCCESS");
        return;
      }

      if (jobResponse.status === "Manual Apply Required") {
        setManualJob(jobResponse);
        pushToast("Manual input required", "WARN");
        return;
      }

      if (jobResponse.status === "Failed") {
        pushToast("Application failed", "ERROR");
        return;
      }

      if (statusResponse.pending_questions?.length) {
        return;
      }
    }
  };

  const filteredJobs = jobs.filter((job) => {
    const statusMatch = statusFilter === "All" || job.status === statusFilter;
    const searchMatch =
      !search ||
      job.title.toLowerCase().includes(search.toLowerCase()) ||
      job.company.toLowerCase().includes(search.toLowerCase());
    const bookmarkMatch = !bookmarkedOnly || job.bookmarked;
    return statusMatch && searchMatch && bookmarkMatch;
  });

  const handleApply = async (job) => {
    setActiveIds((current) => [...current, job.id]);
    try {
      const response = await queueApply(job.id);
      pushToast(response.message || "Application started", "INFO");
      await monitorApplication(job);
      await loadJobs();
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to queue application", "ERROR");
    } finally {
      setActiveIds((current) => current.filter((item) => item !== job.id));
    }
  };

  const handleBookmark = async (job) => {
    try {
      await toggleBookmark(job.id, !job.bookmarked);
      pushToast(job.bookmarked ? "Bookmark removed" : "Job bookmarked", "INFO");
      await loadJobs();
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to update bookmark", "ERROR");
    }
  };

  const handleSubmitAnswers = async (applicationId, answers) => {
    setSubmittingAnswers(true);
    try {
      await submitPendingAnswers(applicationId, answers);
      pushToast("Answers submitted. Resuming application.", "INFO");
      setPendingPromptGroup(null);
      setLastPromptApplicationId(null);
      await loadJobs();
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to submit answers", "ERROR");
    } finally {
      setSubmittingAnswers(false);
    }
  };

  if (loading && jobs.length === 0) {
    return (
      <div className="surface-card flex items-center justify-center p-8">
        <LoadingSpinner label="Loading jobs..." />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <section className="surface-card p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="section-label">Jobs</p>
            <h1 className="mt-2 page-title">Scraped job board</h1>
          </div>

          <button type="button" onClick={loadJobs} className="button-secondary">
            <RefreshCw size={16} />
            Refresh
          </button>
        </div>

        <div className="mt-5 grid gap-3 lg:grid-cols-[1fr_1fr_auto]">
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search title or company"
            className="input-shell"
          />

          <div className="flex flex-wrap gap-2">
            {JOB_STATUS_FILTERS.map((filter) => (
              <button
                key={filter}
                type="button"
                onClick={() => setStatusFilter(filter)}
                className={`rounded-xl border px-4 py-3 text-sm transition ${
                  statusFilter === filter
                    ? "border-[color:var(--text-primary)] bg-[color:var(--text-primary)] text-[color:var(--bg)]"
                    : "border-[color:var(--border)] bg-[color:var(--card)] text-secondary"
                }`}
              >
                <Filter size={14} className="mr-2 inline" />
                {filter}
              </button>
            ))}
          </div>

          <label className="surface-muted flex items-center gap-3 px-4 py-3 text-sm text-secondary">
            <input
              type="checkbox"
              checked={bookmarkedOnly}
              onChange={(event) => setBookmarkedOnly(event.target.checked)}
              className="h-4 w-4 rounded border-[color:var(--border)]"
            />
            Bookmarked only
          </label>
        </div>
      </section>

      <section className="grid gap-3 md:grid-cols-2 2xl:grid-cols-3">
        {filteredJobs.map((job) => (
          <JobCard
            key={job.id}
            job={job}
            busy={activeIds.includes(job.id)}
            onApply={handleApply}
            onBookmark={handleBookmark}
            onOpenDetails={setSelectedJob}
          />
        ))}
      </section>

      {filteredJobs.length === 0 ? (
        <div className="surface-card p-8 text-center text-sm text-secondary">
          No jobs match your current filters.
        </div>
      ) : null}

      <JobDetailsModal
        job={selectedJob}
        busy={selectedJob ? activeIds.includes(selectedJob.id) : false}
        onClose={() => setSelectedJob(null)}
        onApply={handleApply}
      />
      <ManualApplyModal job={manualJob} onClose={() => setManualJob(null)} />
      <PendingQuestionsModal
        promptGroup={pendingPromptGroup}
        busy={submittingAnswers}
        onClose={() => setPendingPromptGroup(null)}
        onSubmit={handleSubmitAnswers}
      />
    </div>
  );
}
