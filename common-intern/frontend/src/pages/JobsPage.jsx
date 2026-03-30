import { useEffect, useState } from "react";
import { Filter, RefreshCw } from "lucide-react";
import { fetchJobs, queueApply, toggleBookmark } from "../api/client";
import JobCard from "../components/JobCard";
import JobDetailsModal from "../components/JobDetailsModal";
import LoadingSpinner from "../components/LoadingSpinner";
import { useToast } from "../components/ToastProvider";

const filters = ["All", "Applied", "Pending", "Skipped", "Failed", "Not Applied"];

export default function JobsPage() {
  const [jobs, setJobs] = useState([]);
  const [statusFilter, setStatusFilter] = useState("All");
  const [search, setSearch] = useState("");
  const [bookmarkedOnly, setBookmarkedOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [activeIds, setActiveIds] = useState([]);
  const [selectedJob, setSelectedJob] = useState(null);
  const { pushToast } = useToast();

  const loadJobs = async () => {
    setLoading(true);
    try {
      const jobsResponse = await fetchJobs();
      setJobs(jobsResponse.items);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJobs();
    const timer = window.setInterval(loadJobs, 12000);
    return () => window.clearInterval(timer);
  }, []);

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
      pushToast(response.message || "Application submitted", "INFO");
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
            <p className="text-xs uppercase tracking-[0.18em] text-white/45">Jobs</p>
            <h1 className="mt-2 text-3xl font-semibold text-white">Scraped job board</h1>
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
            {filters.map((filter) => (
              <button
                key={filter}
                type="button"
                onClick={() => setStatusFilter(filter)}
                className={`rounded-xl border px-4 py-3 text-sm transition ${
                  statusFilter === filter
                    ? "border-white bg-white text-black"
                    : "border-[#222222] bg-[#111111] text-white/70"
                }`}
              >
                <Filter size={14} className="mr-2 inline" />
                {filter}
              </button>
            ))}
          </div>

          <label className="flex items-center gap-3 rounded-xl border border-[#222222] bg-[#111111] px-4 py-3 text-sm text-white/70">
            <input
              type="checkbox"
              checked={bookmarkedOnly}
              onChange={(event) => setBookmarkedOnly(event.target.checked)}
              className="h-4 w-4 rounded border-[#333333] bg-[#0A0A0A]"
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
        <div className="surface-card p-8 text-center text-sm text-white/50">
          No jobs match your current filters.
        </div>
      ) : null}

      <JobDetailsModal job={selectedJob} onClose={() => setSelectedJob(null)} onApply={handleApply} />
    </div>
  );
}
