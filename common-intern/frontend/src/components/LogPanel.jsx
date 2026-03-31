export default function LogPanel({ logs }) {
  return (
    <section className="surface-card p-5">
      <div>
        <p className="section-kicker">Log Panel</p>
        <h2 className="section-title mt-2">Automation activity</h2>
      </div>

      <div className="mt-4 max-h-[420px] space-y-3 overflow-y-auto pr-1">
        {logs.length === 0 ? (
          <div className="empty-state px-4 py-6 text-sm">
            Logs will appear here after scraping or applying starts.
          </div>
        ) : (
          logs.map((log) => (
            <div key={log.id} className="panel-muted rounded-2xl px-4 py-3">
              <div className="flex items-center justify-between gap-3">
                <span className="section-kicker">{log.type}</span>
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
