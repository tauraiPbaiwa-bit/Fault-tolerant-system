import { cn } from "../lib/utils";

function statusFor(info) {
  if (!info) return { label: "--", tone: "neutral", detail: "--" };
  if (info.locked) return { label: "\uD83D\uDD12 LOCKED", tone: "breach", detail: "Security lockdown — reads & writes blocked" };
  if (!info.reachable) return { label: "UNREACHABLE", tone: "fault", detail: "No response" };
  if (info.status_code >= 500) return { label: "ERRORING", tone: "fault", detail: `${info.response_time_ms}ms · HTTP ${info.status_code}` };
  if (info.response_time_ms > 500) return { label: "SLOW", tone: "warn", detail: `${info.response_time_ms}ms · HTTP ${info.status_code}` };
  return { label: "HEALTHY", tone: "ok", detail: `${info.response_time_ms}ms · HTTP ${info.status_code}` };
}

const TONE_BG = {
  ok: "bg-ok/10 border-ok/30",
  warn: "bg-warn/10 border-warn/30",
  fault: "bg-fault/10 border-fault/30",
  breach: "bg-breach/20 border-breach/50",
  neutral: "bg-surface-2 border-border",
};
const TONE_TEXT = { ok: "text-ok", warn: "text-warn", fault: "text-fault", breach: "text-fault", neutral: "text-muted" };

function ServerCard({ label, info }) {
  const s = statusFor(info);
  return (
    <div className={cn("flex-1 rounded-lg border px-3 py-3 text-center", TONE_BG[s.tone])}>
      <div className="font-mono text-[11px] uppercase tracking-wider text-muted">{label}</div>
      <div className={cn("mt-1 text-sm font-bold", TONE_TEXT[s.tone])}>{s.label}</div>
      <div className="mt-1 text-[11px] text-muted">{s.detail}</div>
    </div>
  );
}

export function ServerHealthPanel({ health }) {
  return (
    <div className="flex gap-3">
      <ServerCard label="Primary (:5001)" info={health?.primary} />
      <ServerCard label="Backup (:5002)" info={health?.backup} />
    </div>
  );
}
