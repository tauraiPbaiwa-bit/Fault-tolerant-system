import { useState } from "react";
import { Button } from "./ui/Button";
import { api } from "../lib/api";

const SCENARIOS = {
  cpu_overload: { label: "CPU Overload", cpu_boost: 55, mem_boost: 0, latency_boost: 0, error_boost: 2 },
  memory_exhaustion: { label: "Memory Exhaustion", cpu_boost: 5, mem_boost: 45, latency_boost: 0, error_boost: 5 },
  latency_spike: { label: "Latency Spike", cpu_boost: 0, mem_boost: 0, latency_boost: 250, error_boost: 1 },
  network_congestion: { label: "Network Congestion", cpu_boost: 0, mem_boost: 0, latency_boost: 150, error_boost: 8 },
  service_crash: { label: "Service Crash", cpu_boost: 20, mem_boost: 10, latency_boost: 100, error_boost: 30 },
};

const STEPS = 8;
const STEP_DELAY_MS = 900;

export function FailureScenarioButtons() {
  const [running, setRunning] = useState(false);

  async function trigger(key) {
    if (running) return;
    setRunning(true);
    const target = SCENARIOS[key];
    for (let i = 1; i <= STEPS; i++) {
      const fraction = i / STEPS;
      await api.inject({
        cpu_boost: target.cpu_boost * fraction,
        mem_boost: target.mem_boost * fraction,
        latency_boost: target.latency_boost * fraction,
        error_boost: target.error_boost * fraction,
      });
      await new Promise((r) => setTimeout(r, STEP_DELAY_MS));
    }
    setRunning(false);
  }

  return (
    <div className="flex flex-wrap gap-2">
      {Object.entries(SCENARIOS).map(([key, s]) => (
        <Button key={key} disabled={running} onClick={() => trigger(key)}>
          {s.label}
        </Button>
      ))}
      <Button variant="success" disabled={running} onClick={() => api.clearInjection()}>
        Clear / Reset
      </Button>
    </div>
  );
}
