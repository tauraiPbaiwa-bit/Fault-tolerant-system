"""
Flask app: serves the live dashboard and exposes the monitoring /
prediction / failover API. Run with: python app/main.py
"""

import os
import sqlite3
import time
from flask import Flask, jsonify, render_template, request

import monitoring_agent
import decision_engine

app = Flask(__name__)

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "events.db")

# In-memory system state (kept simple — this is a simulation, not a
# production HA controller)
state = {
    "active_server": "primary",   # "primary" or "backup"
    "last_failover_time": None,
}


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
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
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO events (timestamp, event_type, details) VALUES (?, ?, ?)",
        (time.time(), event_type, details),
    )
    conn.commit()
    conn.close()


@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/api/status")
def api_status():
    """Called by the dashboard on a polling loop. Collects a fresh metrics
    snapshot, scores it, and triggers failover if needed."""
    metrics = monitoring_agent.collect_metrics()

    try:
        prediction = decision_engine.score_metrics(metrics)
    except FileNotFoundError as e:
        return jsonify({"error": str(e)}), 500

    failover_triggered = False
    if prediction["should_failover"] and state["active_server"] == "primary":
        state["active_server"] = "backup"
        state["last_failover_time"] = time.time()
        failover_triggered = True
        log_event("failover", f"Switched to backup, probability={prediction['probability']:.3f}")

    # Auto-recover once conditions look healthy again (demo convenience)
    if not prediction["should_failover"] and state["active_server"] == "backup" and prediction["probability"] < 0.2:
        state["active_server"] = "primary"
        log_event("recovery", "Switched back to primary, conditions normalized")

    log_event("metrics", str({**metrics, "probability": prediction["probability"]}))

    return jsonify({
        "metrics": metrics,
        "prediction": prediction,
        "active_server": state["active_server"],
        "failover_triggered": failover_triggered,
    })


@app.route("/api/inject", methods=["POST"])
def api_inject():
    """Used by simulation/failure_injector.py to push simulated degraded
    conditions into the monitoring agent."""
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
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT timestamp, event_type, details FROM events ORDER BY id DESC LIMIT 50"
    ).fetchall()
    conn.close()
    return jsonify([{"timestamp": r[0], "event_type": r[1], "details": r[2]} for r in rows])


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
