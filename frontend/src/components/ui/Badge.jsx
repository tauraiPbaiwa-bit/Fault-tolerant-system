import { cn } from "../../lib/utils";

const TONES = {
  ok: "bg-ok/10 text-ok border-ok/30",
  warn: "bg-warn/10 text-warn border-warn/30",
  fault: "bg-fault/10 text-fault border-fault/30",
  breach: "bg-breach/20 text-fault border-breach/50",
  neutral: "bg-surface-2 text-muted border-border",
};

export function Badge({ tone = "neutral", className, children }) {
  return (
    <span
      className={cn(
        "inline-block rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-semibold",
        TONES[tone],
        className
      )}
    >
      {children}
    </span>
  );
}
