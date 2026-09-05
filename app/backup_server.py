"""Runs the business app as the BACKUP server, on port 5002.

Start this BEFORE the router. Run with: python app/backup_server.py
"""

import os
from business_app import create_app

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "backup_app.db")
app = create_app(role="backup", db_path=DB_PATH)

if __name__ == "__main__":
    print("Backup server starting on http://127.0.0.1:5002")
    app.run(host="0.0.0.0", port=5002, debug=False)
