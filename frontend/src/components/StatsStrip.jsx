const PILLS = [
  { key: "duration", label: "Session Duration" },
  { key: "orders", label: "Orders Processed" },
  { key: "failovers", label: "Failovers" },
  { key: "recoveries", label: "Recoveries" },
  { key: "uptime", label: "Primary Uptime" },
];

function formatDuration(seconds) {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}m ${s}s`;
}

export function StatsStrip({ stats }) {
  const values = stats
    ? {
        duration: formatDuration(stats.session_seconds),
        orders: stats.total_orders,
        failovers: stats.total_failovers,
        recoveries: stats.total_recoveries,
        uptime: `${stats.primary_uptime_pct.toFixed(0)}%`,
      }
    : {};

  return (
    <div className="flex gap-3">
      {PILLS.map((p) => (
        <div key={p.key} className="flex-1 rounded-xl border border-border bg-surface px-3.5 py-3">
          <div className="font-mono text-[11px] uppercase tracking-wider text-muted">{p.label}</div>
          <div className="mt-0.5 text-xl font-bold">{values[p.key] ?? "--"}</div>
        </div>
      ))}
    </div>
  );
}
