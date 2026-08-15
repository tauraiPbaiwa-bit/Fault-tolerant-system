"""
Optional: simulates concurrent client requests against the app so the
dashboard's "active_requests" context feels realistic during a demo/thesis
recording. Not required for the core prediction/failover logic to work.
"""

import time
import requests
import threading

API_BASE = "http://127.0.0.1:5000"
NUM_CLIENTS = 5
REQUEST_INTERVAL_S = 1.0


def client_loop(client_id: int):
    while True:
        try:
            requests.get(f"{API_BASE}/api/status", timeout=2)
        except requests.RequestException as e:
            print(f"Client {client_id} request failed: {e}")
        time.sleep(REQUEST_INTERVAL_S)


def main():
    threads = []
    for i in range(NUM_CLIENTS):
        t = threading.Thread(target=client_loop, args=(i,), daemon=True)
        t.start()
        threads.append(t)
    print(f"Simulating {NUM_CLIENTS} clients against {API_BASE}. Ctrl+C to stop.")
    while True:
        time.sleep(1)


if __name__ == "__main__":
    main()
