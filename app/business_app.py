"""
This is the actual "business application" a small enterprise would run —
here simplified to a minimal order-taking API. Both the primary and backup
servers run this EXACT same code; the only difference is which port they
listen on and which SQLite file they write to.

Each server instance holds its OWN fault state (delay + error rate,
settable via /simulate_fault) AND its own security lockdown state
(settable via /lockdown). Lockdown is deliberately separate from fault
injection: a "fault" (slow/erroring) is something the AI model reasons
about probabilistically before failing over. A "lockdown" is a security
response -- it blocks reads AND writes immediately and unconditionally,
regardless of what any model thinks, because the cost of a false negative
on a real compromise (data theft/tampering) is unacceptable in a way that
an unnecessary failover simply isn't.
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

    # Per-process fault state (performance degradation -- see business_app docstring)
    fault_state = {"delay_ms": 0.0, "error_rate": 0.0}

    # Per-process security lockdown state. Only THIS server instance is
    # affected -- the other server keeps operating normally.
    lockdown_state = {"locked": False, "reason": None, "locked_at": None}

    def apply_fault() -> bool:
        if fault_state["delay_ms"] > 0:
            time.sleep(fault_state["delay_ms"] / 1000.0)
        if (
            fault_state["error_rate"] > 0
            and random.random() < fault_state["error_rate"]
        ):
            return True
        return False

    def locked_response():
        return (
            jsonify(
                {
                    "error": "This server is locked down following a suspected security incident. "
                    "All reads and writes are blocked until it is verified and restored.",
                    "role": role,
                    "locked": True,
                    "reason": lockdown_state["reason"],
                    "locked_at": lockdown_state["locked_at"],
                }
            ),
            423,
        )  # 423 Locked

    @app.route("/health")
    def health():
        if lockdown_state["locked"]:
            return (
                jsonify(
                    {
                        "status": "locked",
                        "role": role,
                        "locked": True,
                        "reason": lockdown_state["reason"],
                    }
                ),
                423,
            )
        if apply_fault():
            return jsonify({"status": "error", "role": role, "locked": False}), 500
        return jsonify({"status": "ok", "role": role, "locked": False})

    @app.route("/simulate_fault", methods=["POST"])
    def simulate_fault():
        data = request.get_json(force=True)
        fault_state["delay_ms"] = float(data.get("delay_ms", 0))
        fault_state["error_rate"] = max(0.0, min(1.0, float(data.get("error_rate", 0))))
        return jsonify({"ok": True, "role": role, "fault_state": fault_state})

    @app.route("/clear_fault", methods=["POST"])
    def clear_fault():
        fault_state["delay_ms"] = 0.0
        fault_state["error_rate"] = 0.0
        return jsonify({"ok": True, "role": role})

    @app.route("/lockdown", methods=["POST"])
    def lockdown():
        """Engages security lockdown on THIS server. Called by the router
        when an attack is simulated/detected against this specific server."""
        data = request.get_json(force=True) if request.data else {}
        lockdown_state["locked"] = True
        lockdown_state["reason"] = data.get("reason", "suspected security incident")
        lockdown_state["locked_at"] = time.time()
        return jsonify({"ok": True, "role": role, "lockdown_state": lockdown_state})

    @app.route("/restore", methods=["POST"])
    def restore():
        """Clears THIS server's own lockdown flag. Does NOT touch its data --
        the router is responsible for overwriting this server's database
        from the trusted healthy server BEFORE calling this, since data
        written while locked (there shouldn't be any, since writes were
        blocked) or present before the lockdown cannot be assumed safe."""
        lockdown_state["locked"] = False
        lockdown_state["reason"] = None
        lockdown_state["locked_at"] = None
        return jsonify({"ok": True, "role": role})

    @app.route("/orders", methods=["GET"])
    def list_orders():
        if lockdown_state["locked"]:
            return locked_response()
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
        if lockdown_state["locked"]:
            return locked_response()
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
        if lockdown_state["locked"]:
            return jsonify({"count": None, "role": role, "locked": True})
        conn = sqlite3.connect(db_path)
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        conn.close()
        return jsonify({"count": count, "role": role, "locked": False})

    # ---- Internal-only: used by the router during restore, NEVER exposed to
    # normal client traffic. Overwrites this server's entire orders table
    # from a trusted payload, discarding anything currently stored here. ----
    @app.route("/_internal/overwrite_orders", methods=["POST"])
    def overwrite_orders():
        rows = request.get_json(force=True).get("orders", [])
        conn = sqlite3.connect(db_path)
        conn.execute("DELETE FROM orders")
        conn.executemany(
            "INSERT INTO orders (id, customer, item, amount, created_at, written_by) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    r["id"],
                    r["customer"],
                    r["item"],
                    r["amount"],
                    r["created_at"],
                    r["written_by"],
                )
                for r in rows
            ],
        )
        conn.commit()
        conn.close()
        return jsonify({"ok": True, "role": role, "rows_restored": len(rows)})

    return app
