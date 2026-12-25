export function MetricStrip({ items, columns = 'grid-cols-2 md:grid-cols-4' }) {
  return (
    <div
      className={`grid gap-px overflow-hidden rounded-card border border-line bg-line ${columns}`}
    >
      {items.map((item) => (
        <div key={item.label} className="bg-white px-4 py-4">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-medium text-ink-muted">{item.label}</p>
            {item.Icon ? (
              <item.Icon className={`h-4 w-4 ${item.iconClassName ?? 'text-ink-subtle'}`} />
            ) : null}
          </div>
          <p className="mt-2 text-[26px] font-semibold leading-none tracking-tight text-navy-900">
            {item.value}
          </p>
          {item.hint ? <p className="mt-1.5 text-[11px] text-ink-subtle">{item.hint}</p> : null}
        </div>
      ))}
    </div>
  );
}
