import axios from "axios";

const configuredApiUrl = (import.meta.env.VITE_API_URL || "").trim();
const TOKEN_KEY = "job_automation_token";

function readStoredToken() {
  return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);
}

const api = axios.create({
  baseURL: configuredApiUrl || "http://127.0.0.1:8000"
});

api.interceptors.request.use((config) => {
  const token = readStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const loginRequest = async (payload) => (await api.post("/login", payload)).data;
export const signupRequest = async (payload) => (await api.post("/signup", payload)).data;
export const fetchCurrentUser = async () => (await api.get("/me")).data;
export const fetchProfile = async () => (await api.get("/profile")).data;
export const updateProfile = async (payload) => (await api.put("/profile", payload)).data;
export const uploadResume = async (file) => {
  const formData = new FormData();
  formData.append("resume", file);
  return (await api.post("/profile/resume", formData, {
    headers: { "Content-Type": "multipart/form-data" }
  })).data;
};
export const queueScrape = async (payload = {}) => (await api.post("/scrape", payload)).data;
export const fetchJobs = async (params = {}) => (await api.get("/jobs/dashboard", { params })).data;
export const fetchJob = async (jobId) => (await api.get(`/jobs/${jobId}`)).data;
export const toggleBookmark = async (jobId, bookmarked) => (await api.post(`/jobs/${jobId}/bookmark`, { bookmarked })).data;
export const queueApply = async (jobId) => (await api.post("/apply", { job_id: jobId })).data;
export const queueEmailScan = async () => (await api.post("/email/scan")).data;
export const fetchStatus = async () => (await api.get("/status")).data;
export const fetchTimeline = async () => (await api.get("/analytics/timeline")).data;
export const fetchLogs = async (params = {}) => (await api.get("/logs", { params })).data;
export const clearLogs = async () => (await api.post("/logs/clear")).data;
export const clearWorkerLogs = async () => (await api.post("/worker/logs/clear")).data;
export const fetchExportPreview = async () => (await api.get("/jobs/export/preview")).data;
export const submitPendingAnswers = async (applicationId, answers) =>
  (await api.post(`/applications/${applicationId}/respond`, { answers })).data;
export const retryApplication = async (applicationId) =>
  (await api.post(`/applications/${applicationId}/retry`)).data;

export default api;
