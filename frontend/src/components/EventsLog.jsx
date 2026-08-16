import { cn } from "../lib/utils";

const COLOR_BY_TYPE = {
  failover: "text-fault font-semibold",
  security_failover: "text-fault font-semibold",
  security_lockdown: "text-breach font-bold",
  security_restore: "text-ok font-semibold",
  recovery: "text-ok font-semibold",
  comparison: "text-blue-400",
};

export function EventsLog({ events }) {
  return (
    <div className="max-h-[300px] overflow-y-auto text-xs">
      {(events || []).map((e, i) => (
        <div key={i} className="border-b border-border py-1.5 text-muted">
          <span className={cn(COLOR_BY_TYPE[e.event_type])}>
            [{new Date(e.timestamp * 1000).toLocaleTimeString()}] {e.event_type}:
          </span>{" "}
          {e.details.slice(0, 90)}
        </div>
      ))}
      {(!events || events.length === 0) && <div className="text-muted">No events yet.</div>}
    </div>
  );
}
