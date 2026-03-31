export default function PageSkeleton({ cards = 3, rows = 5 }) {
  return (
    <div className="page-shell">
      <section className="surface-card p-5">
        <div className="space-y-3">
          <div className="skeleton skeleton-line h-3 w-28" />
          <div className="skeleton skeleton-line h-7 w-56" />
          <div className="skeleton skeleton-line h-4 w-full max-w-2xl" />
        </div>
      </section>

      <section className={`grid gap-4 ${cards > 2 ? "md:grid-cols-2 xl:grid-cols-3" : "md:grid-cols-2"}`}>
        {Array.from({ length: cards }).map((_, index) => (
          <div key={index} className="surface-card p-5">
            <div className="space-y-3">
              <div className="skeleton skeleton-line h-3 w-24" />
              <div className="skeleton skeleton-line h-7 w-20" />
              <div className="skeleton skeleton-line h-4 w-40" />
            </div>
          </div>
        ))}
      </section>

      <section className="surface-card p-5">
        <div className="space-y-4">
          {Array.from({ length: rows }).map((_, index) => (
            <div key={index} className="panel-muted rounded-xl p-4">
              <div className="space-y-3">
                <div className="skeleton skeleton-line h-4 w-48" />
                <div className="skeleton skeleton-line h-3 w-full" />
                <div className="skeleton skeleton-line h-3 w-4/5" />
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
