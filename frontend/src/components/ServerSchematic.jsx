import { cn } from "../lib/utils";

function ServerBox({ label, active }) {
  return (
    <div
      className={cn(
        "min-w-[130px] flex-1 rounded-xl border-2 px-4 py-4 text-center transition-all",
        active ? "border-ok bg-ok/10 shadow-[0_0_18px_rgba(52,211,153,0.25)]" : "border-border bg-surface-2"
      )}
    >
      <div className="font-mono text-sm font-bold tracking-wide">{label}</div>
      <div className={cn("mt-1 font-mono text-[11px]", active ? "text-ok" : "text-muted")}>
        {active ? "ACTIVE" : "STANDBY"}
      </div>
    </div>
  );
}

export function ServerSchematic({ activeServer }) {
  const primaryActive = activeServer === "primary";
  return (
    <div className="flex items-center justify-center gap-5 py-2">
      <ServerBox label="PRIMARY" active={primaryActive} />
      <div className="font-mono text-xl text-muted">{primaryActive ? "\u2192" : "\u2190"}</div>
      <ServerBox label="BACKUP" active={!primaryActive} />
    </div>
  );
}
