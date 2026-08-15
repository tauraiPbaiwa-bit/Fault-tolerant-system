"""
Replicates order data between the primary and backup SQLite databases.
Direction always follows whichever server is currently ACTIVE (receiving
writes): active -> standby. This means whichever side has been taking
traffic is always the one being copied FROM, so no writes are lost
regardless of which physical role ("primary"/"backup") is active at
any given moment.
"""

import sqlite3


def _fetch_all(db_path):
    conn = sqlite3.connect(db_path)
    rows = conn.execute(
        "SELECT id, customer, item, amount, created_at, written_by FROM orders"
    ).fetchall()
    conn.close()
    return rows


def replicate(source_db_path: str, dest_db_path: str) -> int:
    """Copies rows present in source but missing in dest (by id).
    Returns the number of newly replicated rows."""
    source_rows = _fetch_all(source_db_path)
    if not source_rows:
        return 0

    dest_conn = sqlite3.connect(dest_db_path)
    existing_ids = {r[0] for r in dest_conn.execute("SELECT id FROM orders").fetchall()}

    new_rows = [r for r in source_rows if r[0] not in existing_ids]
    if new_rows:
        dest_conn.executemany(
            "INSERT INTO orders (id, customer, item, amount, created_at, written_by) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            new_rows,
        )
        dest_conn.commit()
    dest_conn.close()
    return len(new_rows)
