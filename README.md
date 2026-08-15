# AI-Based Predictive Fault-Tolerant Server Management System

Starter scaffold for the SPM/RM-style project: predicts server failure before it
happens and triggers failover from a primary to a backup server.

## Folder structure

```
fault-tolerant-system/
├── app/
│   ├── main.py              # Original single-process demo (kept for reference)
│   ├── business_app.py      # Shared order-taking app logic (primary & backup both run this)
│   ├── primary_server.py    # PRIMARY server process — port 5001
│   ├── backup_server.py     # BACKUP server process — port 5002
│   ├── router.py            # Router: monitors, predicts, decides, PROXIES real traffic,
│   │                         # runs background DB replication — port 5000 (this is what
│   │                         # you and the dashboard actually talk to)
│   ├── sync_service.py      # Replicates order rows between primary/backup SQLite DBs
│   ├── monitoring_agent.py  # Collects live metrics with psutil
│   ├── decision_engine.py   # Loads trained model, scores risk, decides failover
│   ├── templates/
│   │   └── dashboard.html   # Live dashboard (Chart.js + replication view)
│   └── static/
│       └── dashboard.js     # Polls API, updates charts, places test orders
├── ml/
│   ├── generate_dataset.py  # Builds synthetic labeled server-metrics dataset
│   └── train_model.py       # Trains RandomForest + XGBoost, compares, saves best
├── simulation/
│   ├── failure_injector.py  # Simulates CPU/memory/latency/crash failures
│   └── load_generator.py    # Simulates client traffic
├── data/                    # Generated CSVs, SQLite DBs land here
├── models/                  # Trained .pkl models land here
├── start_all.bat            # Windows: launches primary, backup, and router together
└── requirements.txt
```

## Setup (Windows, local)

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Run order — two-process (primary/backup) demo

1. `python ml\generate_dataset.py` — creates `data\server_metrics.csv`
2. `python ml\train_model.py` — trains RF & XGBoost, saves the better one to `models\failure_model.pkl`
3. Launch all three processes at once: double-click `start_all.bat`, or run these in three separate terminals (in this order):
   ```powershell
   python app\primary_server.py
   python app\backup_server.py
   python app\router.py
   ```
4. Open the dashboard: **http://127.0.0.1:5000**
5. Place a test order from the dashboard — watch it appear in the **Primary DB** panel, then in the **Backup DB** panel a few seconds later (that's replication working)
6. In another terminal, run `python simulation\failure_injector.py` to trigger a failover — the dashboard badge flips to BACKUP, and any new orders you place now get routed there and replicated back to primary automatically

## How the primary/backup demo actually works

- **Real rerouting**: the router (`router.py`) is the only thing clients talk to. `/orders` requests get proxied via HTTP to whichever backend (`primary_server.py` or `backup_server.py`) is currently marked active — not just a status flag flipping in a dashboard.
- **Real replication**: a background thread in the router copies any new order rows from the active server's SQLite DB into the standby's DB every 3 seconds (`sync_service.py`). Direction always follows whichever server is currently taking writes, so switching back to primary after a failover doesn't lose anything written while backup was active.
- **What you can verify in the demo**: the dashboard's "Primary DB" / "Backup DB" panels show the actual order rows on each side, side by side, refreshed live — this directly answers "can we see data stored on the backup server" with a yes.

## What's intentionally left simple

- Replication is a 3-second polling sync (copy-missing-rows), not real-time streaming replication or a proper WAL-based approach. Fine for a demo; worth naming as a limitation in your thesis.
- Both servers run on `localhost` on different ports rather than separate physical/virtual machines — the logic is identical to a real deployment, just not literally two machines.
- Only order records are replicated (a stand-in for "application state, files, database content"). A real deployment would need this for files and session state too.

## What's intentionally left simple

- Failover is simulated at the application level (a flag that flips from
  "primary" to "backup"), not a real nginx/HAProxy reload. You can extend this
  later if you want a more "real" demo, but it's not needed for the thesis.
- Only Random Forest and XGBoost are compared (per your scope trim) —
  Isolation Forest is included as a bonus anomaly-detection baseline in
  `train_model.py` but is optional to write up.
- SQLite is used only to log events (metrics snapshots, predictions, failover
  events) for your evaluation chapter — not for anything else.

## Next steps for the thesis-writing side

Once you've run this and have real logged metrics/predictions in
`data/events.db`, that's your source for the Performance Evaluation chapter:
accuracy/precision/recall/F1/ROC-AUC come from `train_model.py`'s output;
downtime/failover-time/recovery-time come from the event log timestamps.
