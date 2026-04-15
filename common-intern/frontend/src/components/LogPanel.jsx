const LOG_TYPE_STYLES = {
  INFO: "border-sky-500/30 bg-sky-500/10 text-sky-500",
  ERROR: "border-red-500/30 bg-red-500/10 text-red-500"
};

export default function LogPanel({ logs, onClear, clearing = false }) {
  return (
    <section className="surface-card p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="section-kicker">Log Panel</p>
          <h2 className="section-title mt-2">Automation activity</h2>
        </div>
        <button type="button" onClick={onClear} disabled={clearing || logs.length === 0} className="button-secondary">
          {clearing ? "Clearing..." : "Clear Logs"}
        </button>
      </div>

      <div className="mt-4 max-h-[320px] space-y-3 overflow-y-auto scroll-smooth pr-1">
        {logs.length === 0 ? (
          <div className="empty-state px-4 py-6 text-sm">
            Logs will appear here after scraping or applying starts.
          </div>
        ) : (
          logs.map((log) => (
            <div key={log.id} className="panel-muted rounded-2xl px-4 py-3">
              <div className="flex items-center justify-between gap-3">
                <span
                  className={`inline-flex items-center rounded-full border px-3 py-1 text-[11px] font-semibold tracking-[0.14em] ${
                    LOG_TYPE_STYLES[log.type] || "border-slate-500/30 bg-slate-500/10 text-slate-400"
                  }`}
                >
                  {log.type}
                </span>
                <span className="text-[11px] muted-text">{new Date(log.timestamp).toLocaleString()}</span>
              </div>
              <p className="mt-2 text-sm">{log.message}</p>
            </div>
          ))
        )}
      </div>
    </section>
  );
}
