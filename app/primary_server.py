"""Runs the business app as the PRIMARY server, on port 5001.

Start this BEFORE the router. Run with: python app/primary_server.py
"""

import os
from business_app import create_app

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "primary_app.db")
app = create_app(role="primary", db_path=DB_PATH)

if __name__ == "__main__":
    print("Primary server starting on http://127.0.0.1:5001")
    app.run(host="0.0.0.0", port=5001, debug=False)
