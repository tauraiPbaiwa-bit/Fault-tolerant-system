"""
Simulates the failure conditions described in the proposal (section 10):
CPU overload, memory exhaustion, latency spikes, network congestion, etc.
Pushes them to the running Flask app via /api/inject so you can watch the
dashboard predict and fail over in real time.

Run this while app/main.py is already running.
"""

import time
import requests
import random

API_BASE = "http://127.0.0.1:5000"

FAILURE_SCENARIOS = {
    "cpu_overload": {"cpu_boost": 55, "mem_boost": 0, "latency_boost": 0, "error_boost": 2},
    "memory_exhaustion": {"cpu_boost": 5, "mem_boost": 45, "latency_boost": 0, "error_boost": 5},
    "latency_spike": {"cpu_boost": 0, "mem_boost": 0, "latency_boost": 250, "error_boost": 1},
    "network_congestion": {"cpu_boost": 0, "mem_boost": 0, "latency_boost": 150, "error_boost": 8},
    "service_crash": {"cpu_boost": 20, "mem_boost": 10, "latency_boost": 100, "error_boost": 30},
}


def ramp_up_and_recover(scenario_name: str, ramp_seconds: int = 15, hold_seconds: int = 8):
    target = FAILURE_SCENARIOS[scenario_name]
    print(f"\n=== Injecting failure scenario: {scenario_name} ===")

    steps = 10
    for i in range(1, steps + 1):
        fraction = i / steps
        overrides = {k: v * fraction for k, v in target.items()}
        requests.post(f"{API_BASE}/api/inject", json=overrides)
        print(f"  ramp {i}/{steps}: {overrides}")
        time.sleep(ramp_seconds / steps)

    print(f"  Holding failure state for {hold_seconds}s...")
    time.sleep(hold_seconds)

    print("  Clearing injected failure (simulating recovery)...")
    requests.post(f"{API_BASE}/api/clear_injection")
    time.sleep(3)


def main():
    scenarios = list(FAILURE_SCENARIOS.keys())
    random.shuffle(scenarios)
    for scenario in scenarios:
        ramp_up_and_recover(scenario)
        time.sleep(10)  # cooldown between scenarios


if __name__ == "__main__":
    main()
