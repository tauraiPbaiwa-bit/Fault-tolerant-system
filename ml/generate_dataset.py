"""
Generates a synthetic but realistic server-metrics dataset with labeled
failure events. Each row is one monitoring snapshot (e.g. one second of
server telemetry). A failure "builds up" over a short window before the
label flips to 1, which is what makes the prediction problem meaningful
(the model has to learn the pre-failure pattern, not just detect failure
after it already happened).

Output: data/server_metrics.csv
"""

import numpy as np
import pandas as pd
import os

np.random.seed(42)

N_SAMPLES = 20000
N_FAILURE_EVENTS = 40          # number of failure episodes injected
RAMP_LENGTH = 30                # samples over which metrics degrade before failure
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "server_metrics.csv")


def generate_healthy_baseline(n):
    return pd.DataFrame({
        "cpu_util": np.clip(np.random.normal(35, 8, n), 0, 100),
        "mem_util": np.clip(np.random.normal(45, 10, n), 0, 100),
        "disk_util": np.clip(np.random.normal(50, 12, n), 0, 100),
        "disk_io": np.clip(np.random.normal(20, 6, n), 0, 100),
        "network_latency_ms": np.clip(np.random.normal(15, 5, n), 1, 500),
        "packet_loss_pct": np.clip(np.random.exponential(0.2, n), 0, 100),
        "response_time_ms": np.clip(np.random.normal(120, 25, n), 1, 5000),
        "error_rate_pct": np.clip(np.random.exponential(0.3, n), 0, 100),
        "active_requests": np.clip(np.random.poisson(50, n), 0, None).astype(np.float64),
    })


def inject_failure_ramp(df, start_idx, ramp_len, failure_type):
    """Mutates df in place: degrades metrics over `ramp_len` rows leading
    up to a failure, then marks the failure point and a short recovery."""
    end_idx = min(start_idx + ramp_len, len(df))
    ramp = np.linspace(0, 1, end_idx - start_idx)

    if failure_type == "cpu_overload":
        df.loc[start_idx:end_idx - 1, "cpu_util"] += ramp * 60
        df.loc[start_idx:end_idx - 1, "response_time_ms"] += ramp * 800
    elif failure_type == "memory_exhaustion":
        df.loc[start_idx:end_idx - 1, "mem_util"] += ramp * 50
        df.loc[start_idx:end_idx - 1, "error_rate_pct"] += ramp * 10
    elif failure_type == "disk_failure":
        df.loc[start_idx:end_idx - 1, "disk_util"] += ramp * 45
        df.loc[start_idx:end_idx - 1, "disk_io"] += ramp * 70
    elif failure_type == "latency_spike":
        df.loc[start_idx:end_idx - 1, "network_latency_ms"] += ramp * 300
        df.loc[start_idx:end_idx - 1, "response_time_ms"] += ramp * 1200
    elif failure_type == "network_congestion":
        df.loc[start_idx:end_idx - 1, "packet_loss_pct"] += ramp * 15
        df.loc[start_idx:end_idx - 1, "network_latency_ms"] += ramp * 200
    elif failure_type == "service_crash":
        df.loc[start_idx:end_idx - 1, "error_rate_pct"] += ramp * 40
        df.loc[start_idx:end_idx - 1, "active_requests"] = (
            df.loc[start_idx:end_idx - 1, "active_requests"] * (1 - ramp)
        )

    # Label: last third of the ramp counts as "pre-failure" positive class,
    # so the model learns to predict *before* full failure, not just
    # classify the crash itself.
    label_start = start_idx + int(ramp_len * 0.66)
    df.loc[label_start:end_idx - 1, "failure_within_window"] = 1
    df.loc[start_idx:label_start - 1, "failure_type"] = failure_type


def main():
    df = generate_healthy_baseline(N_SAMPLES)
    df["failure_within_window"] = 0
    df["failure_type"] = "none"

    failure_types = [
        "cpu_overload", "memory_exhaustion", "disk_failure",
        "latency_spike", "network_congestion", "service_crash",
    ]

    # Spread failure events roughly evenly through the timeline, leaving
    # gaps so episodes don't overlap.
    gap = N_SAMPLES // N_FAILURE_EVENTS
    for i in range(N_FAILURE_EVENTS):
        start = i * gap + np.random.randint(10, max(gap - RAMP_LENGTH - 10, 11))
        ftype = failure_types[i % len(failure_types)]
        inject_failure_ramp(df, start, RAMP_LENGTH, ftype)

    # Clip to realistic bounds after adding ramps
    for col in ["cpu_util", "mem_util", "disk_util", "disk_io", "packet_loss_pct", "error_rate_pct"]:
        df[col] = df[col].clip(0, 100)
    df["network_latency_ms"] = df["network_latency_ms"].clip(1, None)
    df["response_time_ms"] = df["response_time_ms"].clip(1, None)
    df["active_requests"] = df["active_requests"].clip(0, None).round().astype(int)

    df.insert(0, "timestamp_s", np.arange(len(df)))

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    df.to_csv(OUTPUT_PATH, index=False)
    print(f"Saved {len(df)} rows to {OUTPUT_PATH}")
    print(df["failure_within_window"].value_counts())


if __name__ == "__main__":
    main()
