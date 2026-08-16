import { cn } from "../../lib/utils";

const VARIANTS = {
  default: "border-border bg-surface-2 text-ink hover:border-ok/50",
  danger: "border-breach/40 bg-breach/10 text-fault hover:border-fault",
  success: "border-ok/40 bg-ok/10 text-ok hover:border-ok",
  ghost: "border-border bg-transparent text-ink hover:bg-surface-2",
};

export function Button({ className, variant = "default", disabled, children, ...props }) {
  return (
    <button
      disabled={disabled}
      className={cn(
        "flex-1 min-w-[110px] rounded-lg border px-3 py-2.5 text-xs font-semibold transition-colors",
        "disabled:cursor-not-allowed disabled:opacity-40",
        VARIANTS[variant],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}
