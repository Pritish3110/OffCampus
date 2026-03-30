const TYPE_COLORS = {
  INFO: "text-secondary",
  ERROR: "text-red-400"
};

export default function LogPanel({ logs }) {
  return (
    <section className="surface-card p-5">
      <div>
        <p className="section-label">Log Panel</p>
        <h2 className="mt-2 text-lg font-semibold text-primary">Automation activity</h2>
      </div>

      <div className="mt-4 max-h-[420px] space-y-3 overflow-y-auto pr-1">
        {logs.length === 0 ? (
          <div className="surface-dashed px-4 py-6 text-sm text-secondary">
            Logs will appear here after scraping, applying, or email scanning starts.
          </div>
        ) : (
          logs.map((log) => (
            <div key={log.id} className="surface-muted px-4 py-3">
              <div className="flex items-center justify-between gap-3">
                <span className={`section-label ${TYPE_COLORS[log.type] || "text-secondary"}`}>{log.type}</span>
                <span className="text-[11px] text-tertiary">{new Date(log.timestamp).toLocaleString()}</span>
              </div>
              <p className="mt-2 text-sm text-primary">{log.message}</p>
            </div>
          ))
        )}
      </div>
    </section>
  );
}
