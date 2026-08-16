import { cn } from "../lib/utils";

function StateBox({ label, triggered, waitingLabel = "Monitoring" }) {
  return (
    <div className={cn("flex-1 rounded-lg border px-3 py-3 text-center", triggered ? "border-fault bg-fault/10" : "border-border")}>
      <div className="font-mono text-[11px] uppercase tracking-wider text-muted">{label}</div>
      <div className={cn("mt-1 text-sm font-bold", triggered && "text-fault")}>
        {triggered ? "FAILED OVER" : waitingLabel}
      </div>
    </div>
  );
}

export function ComparisonPanel({ comparison }) {
  const c = comparison || {};
  let summary = "No completed comparisons yet this session — trigger a scenario below to generate one.";
  if (c.completed_comparisons > 0) {
    summary = `Across ${c.completed_comparisons} completed comparison(s) this session, the AI model failed over on average ${c.avg_lead_time_s.toFixed(1)}s earlier than a traditional threshold-based system would have.`;
  } else if (c.prevented_count > 0) {
    summary = `The AI model acted ${c.prevented_count} time(s) early enough that conditions never reached the traditional failover threshold at all.`;
  }

  return (
    <div>
      <div className="flex gap-3">
        <StateBox label="AI (Predictive)" triggered={c.ai_triggered_this_episode} />
        <StateBox label="Traditional (Reactive)" triggered={c.traditional_triggered_this_episode} waitingLabel="Watching" />
      </div>
      <div className="mt-3 text-center text-xs text-muted">{summary}</div>
    </div>
  );
}
