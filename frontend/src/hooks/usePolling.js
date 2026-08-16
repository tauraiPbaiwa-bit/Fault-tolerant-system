import { useEffect, useRef, useState } from "react";

/**
 * Polls `fetcher` every `intervalMs` and returns the latest result.
 * Runs once immediately, then on the interval. Pass `enabled = false`
 * to pause polling (used by the collapsible records view).
 */
export function usePolling(fetcher, intervalMs, enabled = true) {
  const [data, setData] = useState(null);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;

  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;

    const run = async () => {
      try {
        const result = await fetcherRef.current();
        if (!cancelled) setData(result);
      } catch (err) {
        console.error("Polling error:", err);
      }
    };

    run();
    const id = setInterval(run, intervalMs);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [intervalMs, enabled]);

  return data;
}
