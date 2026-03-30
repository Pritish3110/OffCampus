export default function LogPanel({ logs }) {
  return (
    <section className="surface-card p-5">
      <div>
        <p className="text-xs uppercase tracking-[0.18em] text-white/45">Log Panel</p>
        <h2 className="mt-2 text-lg font-semibold text-white">Automation activity</h2>
      </div>

      <div className="mt-4 max-h-[420px] space-y-3 overflow-y-auto pr-1">
        {logs.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[#222222] px-4 py-6 text-sm text-white/50">
            Logs will appear here after scraping or applying starts.
          </div>
        ) : (
          logs.map((log) => (
            <div key={log.id} className="rounded-xl border border-[#222222] bg-[#0d0d0d] px-4 py-3">
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs uppercase tracking-[0.18em] text-white/45">{log.type}</span>
                <span className="text-[11px] text-white/35">{new Date(log.timestamp).toLocaleString()}</span>
              </div>
              <p className="mt-2 text-sm text-white">{log.message}</p>
            </div>
          ))
        )}
      </div>
    </section>
  );
}
