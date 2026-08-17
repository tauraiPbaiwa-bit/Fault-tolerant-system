"""
The router is the single front door clients and the dashboard talk to.
It does six things:

  1. Monitors server health (monitoring_agent)
  2. Scores failure probability (decision_engine)
  3. Decides which backend is ACTIVE: primary (port 5001) or backup (port 5002)
  4. Proxies real /orders traffic to whichever backend is currently active
     -- this is the actual traffic rerouting, not just a status flag
  5. Replicates data active -> standby TWO ways:
     a) Sync-on-write: immediately after every successful order write, so
        the data-loss window is milliseconds, not seconds
     b) A background poll every SYNC_INTERVAL_S seconds as a safety net,
        in case a sync-on-write call itself fails or is missed
  6. Handles security incidents: /api/simulate_attack immediately locks a
     specific server (blocking its reads AND writes, and excluding it from
     replication in either direction) regardless of what the AI model
     thinks -- this is a deterministic safety response, not a prediction.
     /api/restore_server later overwrites that server's data from the
     still-trusted server before clearing its lock, so nothing written or
     altered during the incident survives.

Start primary_server.py and backup_server.py FIRST, then run this.
Run with: python app/router.py
Dashboard: http://127.0.0.1:5000
"""

import os
import sqlite3
import threading
import time
import requests
from flask import Flask, jsonify, request, send_from_directory

import monitoring_agent
import decision_engine
import sync_service

app = Flask(__name__)

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
PRIMARY_DB = os.path.join(DATA_DIR, "primary_app.db")
BACKUP_DB = os.path.join(DATA_DIR, "backup_app.db")
EVENTS_DB = os.path.join(DATA_DIR, "events.db")

# Built React app (run `npm run build` in frontend/ first -- see frontend/README
# or the project README for the one-time setup). This is served directly by
# Flask so the whole demo is reachable from a single URL: http://127.0.0.1:5000
FRONTEND_DIST = os.path.join(os.path.dirname(__file__), "dist")

PRIMARY_URL = "http://127.0.0.1:5001"
BACKUP_URL = "http://127.0.0.1:5002"

SYNC_INTERVAL_S = 3

state = {
    "active_server": "primary",
    "last_failover_time": None,
    "last_sync_count": 0,
    "last_sync_time": None,
    "session_start": time.time(),
    "total_orders": 0,
    "total_failovers": 0,
    "total_recoveries": 0,
    "primary_seconds": 0.0,
    "backup_seconds": 0.0,
    "last_poll_time": None,
}
state_lock = threading.Lock()

# Tracks which server(s) are currently under security lockdown. Checked
# before every replication call and before every proxied client request --
# a locked server is treated as untrusted, full stop, regardless of what
# the AI model or anything else thinks.
security_state = {"primary": False, "backup": False}
security_lock = threading.Lock()

# Tracks one "failure episode" at a time, comparing when the AI model
# would trigger a failover vs. when a traditional threshold-based system
# would -- this powers the AI-vs-Traditional comparison panel with REAL
# data from whatever failures get injected during this session, not
# fabricated numbers.
comparison_state = {
    "episode_active": False,
    "ai_trigger_time": None,
    "traditional_trigger_time": None,
    "completed_comparisons": [],  # list of {lead_time_s} for episodes where both triggered
    "prevented_count": 0,  # episodes where AI acted and traditional threshold was never breached
}
comparison_lock = threading.Lock()


def init_events_db():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(EVENTS_DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp REAL,
            event_type TEXT,
            details TEXT
        )
    """)
    conn.commit()
    conn.close()


def log_event(event_type: str, details: str):
    conn = sqlite3.connect(EVENTS_DB)
    conn.execute(
        "INSERT INTO events (timestamp, event_type, details) VALUES (?, ?, ?)",
        (time.time(), event_type, details),
    )
    conn.commit()
    conn.close()


def active_backend_url():
    return PRIMARY_URL if state["active_server"] == "primary" else BACKUP_URL


def replication_loop():
    """Background thread: every SYNC_INTERVAL_S seconds, copies any new
    rows from whichever server is active into the standby server's DB.
    Skips entirely if either side is currently locked down -- a locked
    server's data must never be trusted into the healthy side, and the
    healthy side's data must not be pushed into a compromised server."""
    while True:
        try:
            with state_lock:
                active = state["active_server"]
            with security_lock:
                any_locked = security_state["primary"] or security_state["backup"]

            if not any_locked:
                if active == "primary":
                    count = sync_service.replicate(PRIMARY_DB, BACKUP_DB)
                else:
                    count = sync_service.replicate(BACKUP_DB, PRIMARY_DB)

                with state_lock:
                    state["last_sync_count"] = count
                    state["last_sync_time"] = time.time()

                if count > 0:
                    log_event(
                        "replication", f"Synced {count} row(s) from {active} to standby"
                    )
        except Exception as e:
            print(f"Replication error: {e}")
        time.sleep(SYNC_INTERVAL_S)


@app.route("/")
def dashboard():
    index_path = os.path.join(FRONTEND_DIST, "index.html")
    if not os.path.exists(index_path):
        return (
            "Frontend not built yet. Run:\n\n"
            "  cd frontend\n"
            "  npm install\n"
            "  npm run build\n\n"
            "then restart this router.",
            503,
        )
    return send_from_directory(FRONTEND_DIST, "index.html")


@app.route("/assets/<path:filename>")
def frontend_assets(filename):
    return send_from_directory(os.path.join(FRONTEND_DIST, "assets"), filename)


def update_comparison(ai_flag: bool, traditional_flag: bool):
    """Called every poll with the current AI and traditional failover
    decisions. Tracks a single in-progress failure episode and records the
    real lead time (or a full 'prevented' case) once it resolves."""
    now = time.time()
    with comparison_lock:
        if not comparison_state["episode_active"] and (ai_flag or traditional_flag):
            comparison_state["episode_active"] = True
            comparison_state["ai_trigger_time"] = now if ai_flag else None
            comparison_state["traditional_trigger_time"] = (
                now if traditional_flag else None
            )
            return

        if comparison_state["episode_active"]:
            if ai_flag and comparison_state["ai_trigger_time"] is None:
                comparison_state["ai_trigger_time"] = now
            if (
                traditional_flag
                and comparison_state["traditional_trigger_time"] is None
            ):
                comparison_state["traditional_trigger_time"] = now

            if not ai_flag and not traditional_flag:
                # Episode resolved -- record the outcome
                ai_t = comparison_state["ai_trigger_time"]
                trad_t = comparison_state["traditional_trigger_time"]
                if ai_t is not None and trad_t is not None:
                    lead_time = trad_t - ai_t
                    comparison_state["completed_comparisons"].append(lead_time)
                    log_event(
                        "comparison",
                        f"AI led traditional threshold by {lead_time:.1f}s this episode",
                    )
                elif ai_t is not None and trad_t is None:
                    comparison_state["prevented_count"] += 1
                    log_event(
                        "comparison",
                        "AI failover prevented conditions from ever reaching traditional threshold",
                    )
                comparison_state["episode_active"] = False
                comparison_state["ai_trigger_time"] = None
                comparison_state["traditional_trigger_time"] = None


@app.route("/api/comparison")
def api_comparison():
    with comparison_lock:
        completed = list(comparison_state["completed_comparisons"])
        prevented = comparison_state["prevented_count"]
        episode_active = comparison_state["episode_active"]
        ai_triggered = comparison_state["ai_trigger_time"] is not None
        traditional_triggered = comparison_state["traditional_trigger_time"] is not None

    avg_lead_time = sum(completed) / len(completed) if completed else None
    return jsonify(
        {
            "episode_active": episode_active,
            "ai_triggered_this_episode": ai_triggered,
            "traditional_triggered_this_episode": traditional_triggered,
            "completed_comparisons": len(completed),
            "avg_lead_time_s": avg_lead_time,
            "prevented_count": prevented,
        }
    )


@app.route("/api/stats")
def api_stats():
    with state_lock:
        session_seconds = time.time() - state["session_start"]
        primary_seconds = state["primary_seconds"]
        backup_seconds = state["backup_seconds"]
        total_orders = state["total_orders"]
        total_failovers = state["total_failovers"]
        total_recoveries = state["total_recoveries"]

    tracked = primary_seconds + backup_seconds
    uptime_pct = (primary_seconds / tracked * 100) if tracked > 0 else 100.0

    return jsonify(
        {
            "session_seconds": session_seconds,
            "total_orders": total_orders,
            "total_failovers": total_failovers,
            "total_recoveries": total_recoveries,
            "primary_uptime_pct": uptime_pct,
        }
    )


@app.route("/api/status")
def api_status():
    active_url = active_backend_url()
    metrics = monitoring_agent.collect_metrics(active_url)
    try:
        prediction = decision_engine.score_metrics(metrics)
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 500

    traditional_flag = decision_engine.traditional_should_failover(metrics)
    update_comparison(prediction["should_failover"], traditional_flag)

    failover_triggered = False
    now = time.time()
    with state_lock:
        # Attribute elapsed time since the last poll to whichever server
        # was active during that interval -- an approximate but honest
        # basis for the uptime split shown on the dashboard.
        if state["last_poll_time"] is not None:
            elapsed = now - state["last_poll_time"]
            if state["active_server"] == "primary":
                state["primary_seconds"] += elapsed
            else:
                state["backup_seconds"] += elapsed
        state["last_poll_time"] = now

        with security_lock:
            active_is_locked = security_state[state["active_server"]]
            other_server = (
                "backup" if state["active_server"] == "primary" else "primary"
            )
            other_is_locked = security_state[other_server]

        # Security override: if the ACTIVE server is locked down, switch
        # immediately regardless of AI probability -- this is a hard
        # safety rule, not a prediction. Only switch if the other server
        # is NOT also locked (nowhere safe to go otherwise).
        if active_is_locked and not other_is_locked:
            state["active_server"] = other_server
            state["last_failover_time"] = now
            state["total_failovers"] += 1
            failover_triggered = True
            log_event(
                "security_failover",
                f"Active server was locked down -- force-switched to {other_server}",
            )
        elif (
            prediction["should_failover"]
            and state["active_server"] == "primary"
            and not other_is_locked
        ):
            state["active_server"] = "backup"
            state["last_failover_time"] = now
            state["total_failovers"] += 1
            failover_triggered = True
            log_event(
                "failover",
                f"Switched to backup, probability={prediction['probability']:.3f}",
            )

        if (
            not prediction["should_failover"]
            and state["active_server"] == "backup"
            and prediction["probability"] < 0.2
            and not other_is_locked
        ):
            state["active_server"] = "primary"
            state["total_recoveries"] += 1
            log_event("recovery", "Switched back to primary, conditions normalized")

        active = state["active_server"]
        last_sync_count = state["last_sync_count"]
        last_sync_time = state["last_sync_time"]

    log_event("metrics", str({**metrics, "probability": prediction["probability"]}))

    try:
        primary_count = requests.get(f"{PRIMARY_URL}/orders/count", timeout=2).json()[
            "count"
        ]
    except Exception:
        primary_count = None
    try:
        backup_count = requests.get(f"{BACKUP_URL}/orders/count", timeout=2).json()[
            "count"
        ]
    except Exception:
        backup_count = None

    return jsonify(
        {
            "metrics": metrics,
            "prediction": prediction,
            "traditional_should_failover": traditional_flag,
            "active_server": active,
            "failover_triggered": failover_triggered,
            "primary_order_count": primary_count,
            "backup_order_count": backup_count,
            "last_sync_count": last_sync_count,
            "last_sync_time": last_sync_time,
        }
    )


@app.route("/api/inject", methods=["POST"])
def api_inject():
    overrides = request.get_json(force=True)
    monitoring_agent.set_simulated_failure(overrides)
    log_event("failure_injected", str(overrides))
    return jsonify({"ok": True})


@app.route("/api/clear_injection", methods=["POST"])
def api_clear_injection():
    monitoring_agent.clear_simulated_failure()
    log_event("failure_cleared", "")
    return jsonify({"ok": True})


@app.route("/api/events")
def api_events():
    conn = sqlite3.connect(EVENTS_DB)
    rows = conn.execute(
        "SELECT timestamp, event_type, details FROM events ORDER BY id DESC LIMIT 50"
    ).fetchall()
    conn.close()
    return jsonify(
        [{"timestamp": r[0], "event_type": r[1], "details": r[2]} for r in rows]
    )


@app.route("/api/data_view")
def api_data_view():
    """Lets the dashboard show what's actually stored on EACH server, side
    by side -- direct proof that replication is working."""

    def fetch(url):
        try:
            return requests.get(f"{url}/orders", timeout=2).json()[:5]
        except Exception:
            return []

    return jsonify(
        {
            "primary_orders": fetch(PRIMARY_URL),
            "backup_orders": fetch(BACKUP_URL),
        }
    )


@app.route("/api/server_health")
def api_server_health():
    """Pings BOTH primary and backup /health independently, regardless of
    which one is currently 'active'. Also surfaces lockdown state so the
    dashboard can distinguish "slow/erroring" from "security-locked" --
    these need very different visual treatment."""

    def check(url):
        start = time.perf_counter()
        try:
            resp = requests.get(f"{url}/health", timeout=2)
            elapsed = (time.perf_counter() - start) * 1000
            body = resp.json() if resp.content else {}
            return {
                "reachable": True,
                "status_code": resp.status_code,
                "response_time_ms": round(elapsed, 1),
                "locked": body.get("locked", False),
            }
        except requests.RequestException:
            return {
                "reachable": False,
                "status_code": None,
                "response_time_ms": None,
                "locked": False,
            }

    return jsonify(
        {
            "primary": check(PRIMARY_URL),
            "backup": check(BACKUP_URL),
        }
    )


@app.route("/api/simulate_attack", methods=["POST"])
def api_simulate_attack():
    """Simulates a security incident against ONE specific server: locks it
    down immediately (blocking its reads and writes), force-fails-over
    away from it if it was active, and stops replication from touching it
    -- all as an immediate, deterministic response, not something the
    probabilistic AI model decides."""
    data = request.get_json(force=True)
    server = data.get("server")
    if server not in ("primary", "backup"):
        return jsonify({"error": "server must be 'primary' or 'backup'"}), 400

    url = PRIMARY_URL if server == "primary" else BACKUP_URL
    reason = data.get("reason", "simulated attack (demo)")

    try:
        requests.post(f"{url}/lockdown", json={"reason": reason}, timeout=2)
    except requests.RequestException as e:
        return jsonify({"ok": False, "error": str(e)}), 502

    with security_lock:
        security_state[server] = True

    # Immediate force-failover if the locked server was active -- don't
    # wait for the next /api/status poll.
    with state_lock:
        if state["active_server"] == server:
            other = "backup" if server == "primary" else "primary"
            with security_lock:
                other_locked = security_state[other]
            if not other_locked:
                state["active_server"] = other
                state["last_failover_time"] = time.time()
                state["total_failovers"] += 1

    log_event("security_lockdown", f"{server} LOCKED DOWN -- reason: {reason}")
    return jsonify({"ok": True, "server": server, "locked": True})


@app.route("/api/restore_server", methods=["POST"])
def api_restore_server():
    """Restores a locked server: overwrites its ENTIRE database from the
    other (trusted, currently unlocked) server FIRST, discarding anything
    the locked server held -- then clears its lockdown flag. A previously
    compromised server's data is never merged back in, only replaced."""
    data = request.get_json(force=True)
    server = data.get("server")
    if server not in ("primary", "backup"):
        return jsonify({"error": "server must be 'primary' or 'backup'"}), 400

    locked_url = PRIMARY_URL if server == "primary" else BACKUP_URL
    other_server = "backup" if server == "primary" else "primary"
    other_url = BACKUP_URL if server == "primary" else PRIMARY_URL

    with security_lock:
        if security_state[other_server]:
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": f"Cannot restore {server}: {other_server} is also locked, no trusted source available",
                    }
                ),
                409,
            )

    try:
        trusted_orders = sync_service.fetch_all_orders_as_dicts(
            PRIMARY_DB if other_server == "primary" else BACKUP_DB
        )
        requests.post(
            f"{locked_url}/_internal/overwrite_orders",
            json={"orders": trusted_orders},
            timeout=5,
        )
        requests.post(f"{locked_url}/restore", timeout=2)
    except requests.RequestException as e:
        return jsonify({"ok": False, "error": str(e)}), 502

    with security_lock:
        security_state[server] = False

    log_event(
        "security_restore",
        f"{server} restored: {len(trusted_orders)} row(s) overwritten from trusted {other_server}",
    )
    return jsonify({"ok": True, "server": server, "rows_restored": len(trusted_orders)})


@app.route("/api/inject_server_fault", methods=["POST"])
def api_inject_server_fault():
    """Injects a REAL fault into ONE specific server process (primary or
    backup) -- that server will genuinely respond slowly and/or error on
    its own /health and /orders endpoints. The other server is completely
    unaffected, since this calls that process's own /simulate_fault."""
    data = request.get_json(force=True)
    server = data.get("server")
    if server not in ("primary", "backup"):
        return jsonify({"error": "server must be 'primary' or 'backup'"}), 400

    url = PRIMARY_URL if server == "primary" else BACKUP_URL
    try:
        requests.post(
            f"{url}/simulate_fault",
            json={
                "delay_ms": data.get("delay_ms", 0),
                "error_rate": data.get("error_rate", 0),
            },
            timeout=2,
        )
        log_event(
            "server_fault_injected",
            f"{server}: delay={data.get('delay_ms', 0)}ms, error_rate={data.get('error_rate', 0)}",
        )
        return jsonify({"ok": True})
    except requests.RequestException as e:
        return jsonify({"ok": False, "error": str(e)}), 502


@app.route("/api/clear_server_fault", methods=["POST"])
def api_clear_server_fault():
    for url in (PRIMARY_URL, BACKUP_URL):
        try:
            requests.post(f"{url}/clear_fault", timeout=2)
        except requests.RequestException:
            pass
    log_event("server_fault_cleared", "")
    return jsonify({"ok": True})


# ---- Client-facing proxy: real traffic rerouting happens here ----


@app.route("/orders", methods=["GET", "POST"])
def proxy_orders():
    monitoring_agent.record_request()  # real traffic, powers active_requests

    with security_lock:
        # Defensive check: never proxy to a server we know is locked, even
        # if state["active_server"] hasn't been switched away yet.
        if security_state[state["active_server"]]:
            return (
                jsonify(
                    {
                        "error": "Active server is locked down; no traffic can be served right now."
                    }
                ),
                503,
            )

    target = active_backend_url()
    try:
        if request.method == "GET":
            resp = requests.get(f"{target}/orders", timeout=3)
        else:
            resp = requests.post(
                f"{target}/orders", json=request.get_json(force=True), timeout=3
            )
            # Sync-on-write: replicate immediately after a successful write,
            # instead of waiting for the next background poll. This shrinks
            # the data-loss window from "up to SYNC_INTERVAL_S seconds" down
            # to "the time this one replication call takes" (milliseconds).
            # Skipped entirely if either server is locked down.
            if resp.status_code == 201:
                with state_lock:
                    state["total_orders"] += 1
                    active = state["active_server"]
                with security_lock:
                    any_locked = security_state["primary"] or security_state["backup"]
                if not any_locked:
                    try:
                        if active == "primary":
                            count = sync_service.replicate(PRIMARY_DB, BACKUP_DB)
                        else:
                            count = sync_service.replicate(BACKUP_DB, PRIMARY_DB)
                        if count > 0:
                            log_event(
                                "replication",
                                f"Sync-on-write: replicated {count} row(s) immediately after order",
                            )
                    except Exception as e:
                        print(f"Sync-on-write replication error: {e}")
        return jsonify(resp.json()), resp.status_code
    except requests.RequestException as e:
        return jsonify({"error": f"Backend unreachable: {e}"}), 502


if __name__ == "__main__":
    init_events_db()
    t = threading.Thread(target=replication_loop, daemon=True)
    t.start()
    print("Router starting on http://127.0.0.1:5000")
    app.run(host="0.0.0.0", debug=False, port=5000)
