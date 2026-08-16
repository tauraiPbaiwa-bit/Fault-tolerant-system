import { cn } from "../../lib/utils";

export function Card({ className, children, ...props }) {
  return (
    <div
      className={cn(
        "rounded-xl border border-border bg-surface p-4",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardTitle({ className, children, ...props }) {
  return (
    <div
      className={cn(
        "mb-2.5 font-mono text-[11px] font-semibold uppercase tracking-wider text-muted",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}
