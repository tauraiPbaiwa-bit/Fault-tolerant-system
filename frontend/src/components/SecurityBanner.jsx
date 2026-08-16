export function SecurityBanner({ health }) {
  if (!health) return null;
  const locked = ["primary", "backup"].filter((s) => health[s]?.locked);
  if (locked.length === 0) return null;

  return (
    <div className="mb-4 rounded-xl border-2 border-breach bg-breach/10 px-4.5 py-3.5">
      <div className="font-mono text-sm font-bold text-fault">&#128274; SECURITY LOCKDOWN ACTIVE</div>
      <div className="mt-1 text-xs text-fault/80">
        {locked.join(" and ")} locked down. Traffic is being served only by the unaffected server. Restore once verified clean.
      </div>
    </div>
  );
}
