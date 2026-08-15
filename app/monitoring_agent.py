"""
Collects real live metrics from the local machine via psutil, plus real
network latency, response time, and request-volume measurements. Blended
with a simulated "failure state" that the failure_injector can toggle (so
you can demo prediction + failover without actually crashing anything).
"""

import psutil
import socket
import time
import random
import requests
from collections import deque

# Shared mutable state the failure_injector script can perturb via the API.
_simulated_overrides = {
    "cpu_boost": 0.0,
    "mem_boost": 0.0,
    "latency_boost": 0.0,
    "error_boost": 0.0,
    "active": False,
}

# Running state for computing real disk I/O rate between polls
_last_disk_io_bytes = None
_last_disk_io_time = None

# Rolling window of real request timestamps, used to compute a genuine
# active_requests count instead of a simulated random draw
REQUEST_WINDOW_S = 10
_request_timestamps = deque()


def set_simulated_failure(overrides: dict):
    """Called by the failure injector to simulate degrading conditions."""
    _simulated_overrides.update(overrides)
    _simulated_overrides["active"] = True


def clear_simulated_failure():
    _simulated_overrides.update(
        {
            "cpu_boost": 0.0,
            "mem_boost": 0.0,
            "latency_boost": 0.0,
            "error_boost": 0.0,
            "active": False,
        }
    )


def measure_latency_ms(host="8.8.8.8", port=53, timeout=1.5):
    """Real round-trip latency: times how long it takes to open a TCP
    connection to a reliable external host (Google's public DNS). Returns
    None if the connection fails/times out."""
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
        return (time.perf_counter() - start) * 1000  # milliseconds
    except OSError:
        return None


def measure_response_time_ms(backend_url, timeout=2.0):
    """Real response time: times an actual HTTP round trip to the
    currently active backend's /health endpoint. Also records whether that
    check came back as an error, feeding get_real_error_rate_pct() below.
    Returns None if the backend is unreachable or no URL was supplied."""
    if not backend_url:
        return None
    start = time.perf_counter()
    try:
        resp = requests.get(f"{backend_url}/health", timeout=timeout)
        elapsed = (time.perf_counter() - start) * 1000
        _record_health_check(resp.status_code >= 500)
        return elapsed
    except requests.RequestException:
        _record_health_check(True)
        return None


# Rolling window of real health-check outcomes (True = errored) for the
# server that was active at the time, used to compute a genuine
# error_rate_pct instead of a random simulated draw.
HEALTH_HISTORY_WINDOW_S = 15
_health_check_history = deque()


def _record_health_check(is_error: bool):
    now = time.time()
    _health_check_history.append((now, is_error))
    while (
        _health_check_history
        and now - _health_check_history[0][0] > HEALTH_HISTORY_WINDOW_S
    ):
        _health_check_history.popleft()


def get_real_error_rate_pct() -> float:
    """Percentage of real health checks in the rolling window that came
    back as an error (HTTP 5xx or unreachable)."""
    now = time.time()
    while (
        _health_check_history
        and now - _health_check_history[0][0] > HEALTH_HISTORY_WINDOW_S
    ):
        _health_check_history.popleft()
    if not _health_check_history:
        return 0.0
    errors = sum(1 for _, is_err in _health_check_history if is_err)
    return (errors / len(_health_check_history)) * 100


def record_request():
    """Called by the router every time it proxies a real /orders request.
    Powers a genuine rolling count of active traffic (active_requests)
    instead of a simulated random number."""
    now = time.time()
    _request_timestamps.append(now)
    _prune_old_requests(now)


def _prune_old_requests(now=None):
    if now is None:
        now = time.time()
    while _request_timestamps and now - _request_timestamps[0] > REQUEST_WINDOW_S:
        _request_timestamps.popleft()


def get_active_request_count() -> int:
    _prune_old_requests()
    return len(_request_timestamps)


def collect_metrics(active_backend_url: str = None) -> dict:
    """Returns one snapshot of server metrics in the same shape as the
    training dataset's feature columns, so the model can score it directly.

    active_backend_url: pass the currently-active backend's base URL
    (e.g. "http://127.0.0.1:5001") to get a REAL response_time_ms via an
    actual HTTP round trip. If omitted, response_time_ms falls back to a
    simulated placeholder (useful for main.py's single-process demo, which
    has no real backend to ping)."""
    global _last_disk_io_bytes, _last_disk_io_time

    cpu = psutil.cpu_percent(interval=0.2) + _simulated_overrides["cpu_boost"]
    mem = psutil.virtual_memory().percent + _simulated_overrides["mem_boost"]
    disk = psutil.disk_usage("/").percent

    # Real disk I/O rate: bytes transferred since the last snapshot, scaled
    # into a rough 0-100 "load" figure against an assumed 50 MB/s baseline.
    counters = psutil.disk_io_counters()
    now = time.time()
    disk_io = 0.0
    if counters is not None:
        total_bytes = counters.read_bytes + counters.write_bytes
        if _last_disk_io_bytes is not None and _last_disk_io_time is not None:
            elapsed = max(now - _last_disk_io_time, 0.01)
            bytes_per_sec = (total_bytes - _last_disk_io_bytes) / elapsed
            baseline_bytes_per_sec = 50 * 1024 * 1024  # 50 MB/s assumed baseline
            disk_io = min(100.0, (bytes_per_sec / baseline_bytes_per_sec) * 100)
        _last_disk_io_bytes = total_bytes
        _last_disk_io_time = now

    # Real network latency via TCP connect timing
    real_latency = measure_latency_ms()
    if real_latency is None:
        latency = 999.0  # connection failed entirely -- treat as severe spike
    else:
        latency = real_latency + _simulated_overrides["latency_boost"]

    # Real response time via HTTP round trip to the active backend
    real_response_time = measure_response_time_ms(active_backend_url)
    if real_response_time is not None:
        response_time = real_response_time + _simulated_overrides["latency_boost"] * 3
    elif active_backend_url:
        # A URL was given but the backend didn't respond -- that's a real
        # signal (backend is down/unreachable), not a random placeholder
        response_time = 3000.0
    else:
        # No backend URL available (e.g. old single-process demo) -- fall
        # back to a simulated placeholder
        response_time = (
            120 + random.uniform(-20, 20) + _simulated_overrides["latency_boost"] * 3
        )

    # error_rate_pct is now REAL: derived from actual health-check outcomes
    # against the active backend (see measure_response_time_ms above),
    # plus any global simulated error_boost from the host-level scenario
    # buttons for backward compatibility with those demos.
    packet_loss = max(0.0, random.expovariate(5)) + (
        _simulated_overrides["error_boost"] * 0.1
    )
    error_rate = get_real_error_rate_pct() + _simulated_overrides["error_boost"]

    # Real active_requests: rolling count of orders actually proxied
    # through the router in the last REQUEST_WINDOW_S seconds
    active_requests = get_active_request_count()

    return {
        "cpu_util": min(100.0, cpu),
        "mem_util": min(100.0, mem),
        "disk_util": disk,
        "disk_io": disk_io,
        "network_latency_ms": max(1.0, latency),
        "packet_loss_pct": min(100.0, packet_loss),
        "response_time_ms": max(1.0, response_time),
        "error_rate_pct": min(100.0, error_rate),
        "active_requests": active_requests,
        "timestamp": time.time(),
    }
