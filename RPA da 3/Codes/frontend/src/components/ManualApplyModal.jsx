export default function ManualApplyModal({ job, busy, onCancel, onContinue }) {
  if (!job) {
    return null;
  }

  return (
    <div className="modal-backdrop fixed inset-0 z-50 flex items-center justify-center px-4">
      <div className="surface-card w-full max-w-lg p-6">
        <p className="section-kicker">Manual Application</p>
        <h2 className="page-title mt-2">{job.title}</h2>
        <p className="mt-2 muted-text">{job.company}</p>

        <div className="panel-muted mt-5 rounded-2xl p-4">
          <p className="body-copy">
            {job.manual_reason || "This job requires manual application steps. Continue to open the job posting and mark it as requiring manual follow-up."}
          </p>
        </div>

        <div className="mt-6 flex flex-wrap justify-end gap-3">
          <button type="button" onClick={onCancel} className="button-secondary" disabled={busy}>
            Cancel
          </button>
          <button type="button" onClick={onContinue} className="button-primary" disabled={busy}>
            {busy ? "Opening..." : "Continue"}
          </button>
        </div>
      </div>
    </div>
  );
}
