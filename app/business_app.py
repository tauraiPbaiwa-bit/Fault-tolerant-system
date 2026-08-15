"""
This is the actual "business application" a small enterprise would run —
here simplified to a minimal order-taking API. Both the primary and backup
servers run this EXACT same code; the only difference is which port they
listen on and which SQLite file they write to. That's what makes this a
genuine (if minimal) primary/backup pair instead of one process pretending
to be two.

Each server instance also holds its OWN fault state (delay + error rate),
settable via /simulate_fault. This lets a demo genuinely degrade ONE
specific server -- e.g. make primary slow/erroring while backup keeps
responding normally -- rather than injecting a single global fake number
that both servers would be equally "subject to". Router health checks
against each server's real /health endpoint then pick up a REAL,
per-server difference.
"""

import os
import sqlite3
import uuid
import time
import random
from flask import Flask, jsonify, request


def init_db(db_path):
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY,
            customer TEXT,
            item TEXT,
            amount REAL,
            created_at REAL,
            written_by TEXT
        )
    """)
    conn.commit()
    conn.close()


def create_app(role: str, db_path: str):
    app = Flask(__name__)
    init_db(db_path)

    # Per-process fault state. Only THIS server instance is affected --
    # the other process (primary or backup) knows nothing about it.
    fault_state = {"delay_ms": 0.0, "error_rate": 0.0}

    def apply_fault() -> bool:
        """Sleeps for the injected delay (if any) and returns True if this
        call should simulate an error, based on this specific process's
        own fault state."""
        if fault_state["delay_ms"] > 0:
            time.sleep(fault_state["delay_ms"] / 1000.0)
        if (
            fault_state["error_rate"] > 0
            and random.random() < fault_state["error_rate"]
        ):
            return True
        return False

    @app.route("/health")
    def health():
        if apply_fault():
            return jsonify({"status": "error", "role": role}), 500
        return jsonify({"status": "ok", "role": role})

    @app.route("/simulate_fault", methods=["POST"])
    def simulate_fault():
        """Sets THIS server's own fault state. Does not affect the other
        server at all -- that's the point."""
        data = request.get_json(force=True)
        fault_state["delay_ms"] = float(data.get("delay_ms", 0))
        fault_state["error_rate"] = max(0.0, min(1.0, float(data.get("error_rate", 0))))
        return jsonify({"ok": True, "role": role, "fault_state": fault_state})

    @app.route("/clear_fault", methods=["POST"])
    def clear_fault():
        fault_state["delay_ms"] = 0.0
        fault_state["error_rate"] = 0.0
        return jsonify({"ok": True, "role": role})

    @app.route("/orders", methods=["GET"])
    def list_orders():
        conn = sqlite3.connect(db_path)
        rows = conn.execute(
            "SELECT id, customer, item, amount, created_at, written_by "
            "FROM orders ORDER BY created_at DESC"
        ).fetchall()
        conn.close()
        return jsonify(
            [
                {
                    "id": r[0],
                    "customer": r[1],
                    "item": r[2],
                    "amount": r[3],
                    "created_at": r[4],
                    "written_by": r[5],
                }
                for r in rows
            ]
        )

    @app.route("/orders", methods=["POST"])
    def create_order():
        if apply_fault():
            return jsonify({"error": "simulated fault", "role": role}), 500

        data = request.get_json(force=True)
        order_id = str(uuid.uuid4())
        conn = sqlite3.connect(db_path)
        conn.execute(
            "INSERT INTO orders (id, customer, item, amount, created_at, written_by) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                order_id,
                data.get("customer", "unknown"),
                data.get("item", "unknown"),
                float(data.get("amount", 0)),
                time.time(),
                role,
            ),
        )
        conn.commit()
        conn.close()
        return jsonify({"id": order_id, "handled_by": role}), 201

    @app.route("/orders/count")
    def count_orders():
        conn = sqlite3.connect(db_path)
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        conn.close()
        return jsonify({"count": count, "role": role})

    return app
