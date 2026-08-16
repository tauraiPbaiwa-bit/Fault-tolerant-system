"""
Replicates order data between the primary and backup SQLite databases.
Direction always follows whichever server is currently ACTIVE (receiving
writes): active -> standby. This means whichever side has been taking
traffic is always the one being copied FROM, so no writes are lost
regardless of which physical role ("primary"/"backup") is active at
any given moment.

fetch_all_orders_as_dicts() supports the restore flow (router.py):
after a locked server is cleared, its data is fully overwritten from the
trusted healthy server via each server's /_internal/overwrite_orders
endpoint, rather than merged in -- anything the locked server held is
treated as untrustworthy and discarded, not preserved.
"""

import sqlite3


def _fetch_all(db_path):
    conn = sqlite3.connect(db_path)
    rows = conn.execute(
        "SELECT id, customer, item, amount, created_at, written_by FROM orders"
    ).fetchall()
    conn.close()
    return rows


def fetch_all_orders_as_dicts(db_path):
    rows = _fetch_all(db_path)
    return [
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


def replicate(source_db_path: str, dest_db_path: str) -> int:
    """Copies rows present in source but missing in dest (by id).
    Returns the number of newly replicated rows. Used for ROUTINE sync
    only -- never call this involving a locked server (see router.py,
    which skips replication entirely while either side is locked)."""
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
