import { useEffect, useMemo, useState } from "react";
import { Download, Filter, RefreshCw } from "lucide-react";
import { fetchExportPreview, fetchJobs, queueApply, queueScrape, toggleBookmark } from "../api/client";
import JobCard from "../components/JobCard";
import JobDetailsModal from "../components/JobDetailsModal";
import LoadingSpinner from "../components/LoadingSpinner";
import ManualApplyModal from "../components/ManualApplyModal";
import PageSkeleton from "../components/PageSkeleton";
import { useToast } from "../components/ToastProvider";

const statusFilters = [
  "All",
  "Applied",
  "Pending",
  "Manual Required",
  "Manual Apply Required",
  "In Review",
  "Interview",
  "Offer",
  "Rejected",
  "Skipped",
  "Failed",
  "Not Applied"
];

const categoryFilters = ["All Jobs", "Easy Apply Jobs", "Manual Apply Jobs"];
const knownPlatforms = ["LinkedIn", "Wellfound", "WeWorkRemotely", "RemoteOK", "Arbeitnow", "Indeed", "Glassdoor", "Other"];
const sortOptions = [
  { value: "recency", label: "Newest first" },
  { value: "relevance", label: "Recommended first" }
];

function escapeSpreadsheetValue(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function buildExcelTable(jobItems) {
  const rows = jobItems.map((job) => `
    <tr>
      <td>${escapeSpreadsheetValue(job.title)}</td>
      <td>${escapeSpreadsheetValue(job.company)}</td>
      <td>${escapeSpreadsheetValue(job.location)}</td>
      <td>${escapeSpreadsheetValue(job.category)}</td>
      <td>${escapeSpreadsheetValue(job.platform || job.source || "Unknown")}</td>
      <td>${escapeSpreadsheetValue(job.posted_label)}</td>
      <td>${escapeSpreadsheetValue(job.status)}</td>
      <td>${escapeSpreadsheetValue(job.match_percentage ?? "")}</td>
      <td>${escapeSpreadsheetValue(job.link)}</td>
    </tr>
  `).join("");

  return `
    <html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:x="urn:schemas-microsoft-com:office:excel">
      <head>
        <meta charset="UTF-8" />
      </head>
      <body>
        <table>
          <thead>
            <tr>
              <th>Title</th>
              <th>Company</th>
              <th>Location</th>
              <th>Category</th>
              <th>Platform</th>
              <th>Posted</th>
              <th>Status</th>
              <th>Match Percentage</th>
              <th>Link</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </body>
    </html>
  `;
}

export default function JobsPage() {
  const [jobs, setJobs] = useState([]);
  const [statusFilter, setStatusFilter] = useState("All");
  const [categoryFilter, setCategoryFilter] = useState("All Jobs");
  const [platformFilter, setPlatformFilter] = useState("all");
  const [sortBy, setSortBy] = useState("relevance");
  const [timeFilter, setTimeFilter] = useState("7d");
  const [recommendedOnly, setRecommendedOnly] = useState(false);
  const [minScore, setMinScore] = useState("all");
  const [search, setSearch] = useState("");
  const [bookmarkedOnly, setBookmarkedOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [queueingScan, setQueueingScan] = useState(false);
  const [downloadingExcel, setDownloadingExcel] = useState(false);
  const [activeIds, setActiveIds] = useState([]);
  const [selectedJob, setSelectedJob] = useState(null);
  const [manualJob, setManualJob] = useState(null);
  const { pushToast } = useToast();

  const loadJobs = async () => {
    setLoading(true);
    try {
      const jobsResponse = await fetchJobs({
        platform: platformFilter === "all" ? undefined : platformFilter,
        sort_by: sortBy,
        time_filter: timeFilter,
        recommended_only: recommendedOnly || undefined,
        min_score: minScore === "all" ? undefined : Number(minScore)
      });
      setJobs(jobsResponse.items);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
    const timer = window.setInterval(loadJobs, 12000);
    return () => window.clearInterval(timer);
  }, [platformFilter, sortBy, timeFilter, recommendedOnly, minScore]);

  const platformCounts = useMemo(() => {
    return jobs.reduce((counts, job) => {
      const label = job.platform || job.source || "Unknown";
      counts[label] = (counts[label] || 0) + 1;
      return counts;
    }, {});
  }, [jobs]);

  const platformOptions = useMemo(() => {
    const presentPlatforms = Object.keys(platformCounts);
    const orderedKnownPlatforms = knownPlatforms.filter((platform) => presentPlatforms.includes(platform));
    const extraPlatforms = presentPlatforms
      .filter((platform) => !knownPlatforms.includes(platform))
      .sort((left, right) => left.localeCompare(right));
    return [...orderedKnownPlatforms, ...extraPlatforms];
  }, [platformCounts]);

  const filteredJobs = jobs.filter((job) => {
    const statusMatch = statusFilter === "All" || job.status === statusFilter;
    const platformLabel = job.platform || job.source || "Unknown";
    const platformMatch = platformFilter === "all" || platformLabel === platformFilter;
    const categoryMatch =
      categoryFilter === "All Jobs" ||
      (categoryFilter === "Easy Apply Jobs" && job.category === "Easy Apply") ||
      (categoryFilter === "Manual Apply Jobs" && job.category === "Manual Apply");
    const searchMatch =
      !search ||
      job.title.toLowerCase().includes(search.toLowerCase()) ||
      job.company.toLowerCase().includes(search.toLowerCase());
    const bookmarkMatch = !bookmarkedOnly || job.bookmarked;
    return statusMatch && platformMatch && categoryMatch && searchMatch && bookmarkMatch;
  });

  const handleApply = async (job) => {
    if (job.category === "Manual Apply" || (job.feasibility || job.apply_mode) !== "easy_apply") {
      setManualJob(job);
      return;
    }

    setActiveIds((current) => [...current, job.id]);
    try {
      const response = await queueApply(job.id);
      pushToast(response.message || "Application queued.", "INFO");
      await loadJobs();
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to queue application.", "ERROR");
    } finally {
      setActiveIds((current) => current.filter((item) => item !== job.id));
    }
  };

  const handleManualContinue = async () => {
    if (!manualJob) {
      return;
    }

    setActiveIds((current) => [...current, manualJob.id]);
    try {
      window.open(manualJob.link, "_blank", "noopener,noreferrer");
      const response = await queueApply(manualJob.id);
      pushToast(response.message || "Manual application required.", "INFO");
      setManualJob(null);
      await loadJobs();
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to mark job for manual apply.", "ERROR");
    } finally {
      setActiveIds((current) => current.filter((item) => item !== manualJob.id));
    }
  };

  const handleBookmark = async (job) => {
    try {
      await toggleBookmark(job.id, !job.bookmarked);
      pushToast(job.bookmarked ? "Bookmark removed." : "Job bookmarked.", "INFO");
      await loadJobs();
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to update bookmark.", "ERROR");
    }
  };

  if (loading && jobs.length === 0) {
    return <PageSkeleton cards={3} rows={4} />;
  }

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

  const handleDownloadExcel = async () => {
    setDownloadingExcel(true);
    try {
      const preview = await fetchExportPreview();
      const exportItems = Array.isArray(preview?.items) ? preview.items : [];

      if (exportItems.length === 0) {
        pushToast("No scraped jobs are available to export yet.", "ERROR");
        return;
      }

      const workbookHtml = buildExcelTable(exportItems);
      const blob = new Blob([`\ufeff${workbookHtml}`], {
        type: "application/vnd.ms-excel;charset=utf-8;"
      });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      const stamp = new Date().toISOString().slice(0, 10);
      link.href = url;
      link.download = `scraped_jobs_${stamp}.xls`;
      link.click();
      window.URL.revokeObjectURL(url);
      pushToast("Excel export downloaded.", "INFO");
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to download Excel export.", "ERROR");
    } finally {
      setDownloadingExcel(false);
    }
  };

  return (
    <div className="page-shell">
      <section className="surface-card p-5">
        <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
          <div>
            <p className="section-kicker">Jobs</p>
            <h1 className="page-title mt-2">Scraped job board</h1>
            <p className="body-copy mt-2">
              Filter by status or apply category, then automate Easy Apply jobs or continue manual workflows.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={handleDownloadExcel} disabled={downloadingExcel} className="button-secondary">
              <Download size={16} />
              {downloadingExcel ? "Preparing Excel..." : "Download Excel"}
            </button>
            <button type="button" onClick={loadJobs} className="button-secondary">
              <RefreshCw size={16} />
              Refresh
            </button>
          </div>
        </div>

        <div className="mt-5 grid gap-3 xl:grid-cols-[1fr_1fr_auto]">
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search title or company"
            className="input-shell"
          />

          <div className="flex flex-wrap gap-2">
            {categoryFilters.map((filter) => (
              <button
                key={filter}
                type="button"
                onClick={() => setCategoryFilter(filter)}
                className={`theme-pill rounded-xl px-4 py-3 text-sm ${categoryFilter === filter ? "is-active" : ""}`}
              >
                {filter}
              </button>
            ))}
          </div>

          <div className="flex flex-col gap-3">
            <label className="panel-muted flex items-center gap-3 rounded-xl px-4 py-3 text-sm">
              <input
                type="checkbox"
                checked={bookmarkedOnly}
                onChange={(event) => setBookmarkedOnly(event.target.checked)}
                className="h-4 w-4 rounded border-[color:var(--border)]"
              />
              Bookmarked only
            </label>
            <label className="panel-muted flex items-center gap-3 rounded-xl px-4 py-3 text-sm">
              <input
                type="checkbox"
                checked={recommendedOnly}
                onChange={(event) => setRecommendedOnly(event.target.checked)}
                className="h-4 w-4 rounded border-[color:var(--border)]"
              />
              Recommended only
            </label>
          </div>
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-[minmax(0,280px)_1fr]">
          <label className="block">
            <span className="mb-2 block text-sm font-medium">Site source</span>
            <select
              value={platformFilter}
              onChange={(event) => setPlatformFilter(event.target.value)}
              className="input-shell"
            >
              <option value="all">All sites ({jobs.length})</option>
              {platformOptions.map((platform) => (
                <option key={platform} value={platform}>
                  {platform} ({platformCounts[platform] || 0})
                </option>
              ))}
            </select>
          </label>
          <div className="panel-muted flex items-center rounded-xl px-4 py-3 text-sm muted-text">
            {platformFilter === "all"
              ? "Showing jobs from every available source in this scrape."
              : `Filtering current results to ${platformFilter} jobs only.`}
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {sortOptions.map((option) => (
            <button
              key={option.value}
              type="button"
              onClick={() => setSortBy(option.value)}
              className={`theme-pill rounded-xl px-4 py-2 text-sm ${sortBy === option.value ? "is-active" : ""}`}
            >
              {option.label}
            </button>
          ))}
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {["24h", "3d", "7d", "all"].map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => setTimeFilter(option)}
              className={`theme-pill rounded-xl px-4 py-2 text-sm ${timeFilter === option ? "is-active" : ""}`}
            >
              Time: {option}
            </button>
          ))}
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {[
            { label: "All scores", value: "all" },
            { label: "0.4+", value: "0.4" },
            { label: "0.6+", value: "0.6" },
            { label: "0.8+", value: "0.8" }
          ].map((option) => (
            <button
              key={option.value}
              type="button"
              onClick={() => setMinScore(option.value)}
              className={`theme-pill rounded-xl px-4 py-2 text-sm ${minScore === option.value ? "is-active" : ""}`}
            >
              Score: {option.label}
            </button>
          ))}
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {statusFilters.map((filter) => (
            <button
              key={filter}
              type="button"
              onClick={() => setStatusFilter(filter)}
              className={`theme-pill rounded-xl px-4 py-2 text-sm ${statusFilter === filter ? "is-active" : ""}`}
            >
              <Filter size={14} className="mr-2 inline" />
              {filter}
            </button>
          ))}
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
        <div className="empty-state p-8 text-sm">
          <p>No jobs found. Try adjusting your search.</p>
          <button type="button" onClick={handleScanJobs} disabled={queueingScan} className="button-primary">
            {queueingScan ? <LoadingSpinner label="Starting scan..." /> : "Scan Jobs"}
          </button>
        </div>
      ) : null}

      <JobDetailsModal job={selectedJob} onClose={() => setSelectedJob(null)} onApply={handleApply} />
      <ManualApplyModal
        job={manualJob}
        busy={manualJob ? activeIds.includes(manualJob.id) : false}
        onCancel={() => setManualJob(null)}
        onContinue={handleManualContinue}
      />
    </div>
  );
}
