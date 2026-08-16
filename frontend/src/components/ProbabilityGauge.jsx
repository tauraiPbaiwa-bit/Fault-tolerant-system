const ARC_LENGTH = 283;

function colorFor(pct, threshold) {
  if (pct >= threshold) return "var(--color-fault)";
  if (pct >= threshold * 0.6) return "var(--color-warn)";
  return "var(--color-ok)";
}

export function ProbabilityGauge({ probability = 0, threshold = 0.6 }) {
  const pct = Math.max(0, Math.min(1, probability));
  const offset = ARC_LENGTH * (1 - pct);
  const color = colorFor(pct, threshold);
  const thresholdDeg = threshold * 180;

  return (
    <div className="flex flex-col items-center py-1">
      <svg width={220} height={130} viewBox="0 0 220 130">
        <path d="M 20 110 A 90 90 0 0 1 200 110" stroke="var(--color-border)" strokeWidth="16" fill="none" strokeLinecap="round" />
        <path
          d="M 20 110 A 90 90 0 0 1 200 110"
          stroke={color}
          strokeWidth="16"
          fill="none"
          strokeLinecap="round"
          strokeDasharray={ARC_LENGTH}
          strokeDashoffset={offset}
          style={{ transition: "stroke-dashoffset 0.4s ease, stroke 0.4s ease" }}
        />
        <line
          x1="110" y1="110" x2="110" y2="30"
          stroke="var(--color-muted)" strokeWidth="2" strokeDasharray="3,3"
          transform={`rotate(${thresholdDeg} 110 110)`}
        />
      </svg>
      <div className="-mt-12 font-mono text-3xl font-extrabold" style={{ color }}>
        {(pct * 100).toFixed(0)}%
      </div>
      <div className="mt-1 text-[11px] text-muted">
        Predicted failure probability &middot; threshold {(threshold * 100).toFixed(0)}%
      </div>
    </div>
  );
}
