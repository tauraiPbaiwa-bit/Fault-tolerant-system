"""
Trains and compares failure-prediction models:
  - Random Forest (baseline, per proposal section 9.1)
  - XGBoost (comparison model)
  - Isolation Forest (optional anomaly-detection baseline)

Uses 5-fold stratified cross-validation and reports accuracy, precision,
recall, F1, and ROC-AUC — matching the evaluation table in the proposal
(section 12.3). Saves the best-performing supervised model to
models/failure_model.pkl for the Flask app to load.
"""

import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.metrics import make_scorer, accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
from xgboost import XGBClassifier

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "server_metrics.csv")
MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "failure_model.pkl")

FEATURE_COLS = [
    "cpu_util", "mem_util", "disk_util", "disk_io",
    "network_latency_ms", "packet_loss_pct", "response_time_ms",
    "error_rate_pct", "active_requests",
]
TARGET_COL = "failure_within_window"


def evaluate_model(model, X, y, name):
    scoring = {
        "accuracy": make_scorer(accuracy_score),
        "precision": make_scorer(precision_score, zero_division=0),
        "recall": make_scorer(recall_score, zero_division=0),
        "f1": make_scorer(f1_score, zero_division=0),
        "roc_auc": "roc_auc",
    }
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    results = cross_validate(model, X, y, cv=cv, scoring=scoring)

    print(f"\n--- {name} (5-fold stratified CV) ---")
    summary = {}
    for metric in scoring:
        mean_val = results[f"test_{metric}"].mean()
        std_val = results[f"test_{metric}"].std()
        summary[metric] = mean_val
        print(f"{metric:10s}: {mean_val:.4f} (+/- {std_val:.4f})")
    return summary


def main():
    df = pd.read_csv(DATA_PATH)
    X = df[FEATURE_COLS]
    y = df[TARGET_COL]

    rf = RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42, n_jobs=-1)
    xgb = XGBClassifier(
        n_estimators=200, max_depth=6, learning_rate=0.1,
        eval_metric="logloss", random_state=42,
    )

    rf_scores = evaluate_model(rf, X, y, "Random Forest (baseline)")
    xgb_scores = evaluate_model(xgb, X, y, "XGBoost")

    # Optional unsupervised baseline for comparison / discussion section
    print("\n--- Isolation Forest (unsupervised anomaly detection, optional) ---")
    iso = IsolationForest(contamination=y.mean(), random_state=42)
    iso.fit(X)
    iso_pred = (iso.predict(X) == -1).astype(int)
    print(f"accuracy  : {accuracy_score(y, iso_pred):.4f}")
    print(f"precision : {precision_score(y, iso_pred, zero_division=0):.4f}")
    print(f"recall    : {recall_score(y, iso_pred, zero_division=0):.4f}")

    # Pick the better supervised model by F1 (balances precision/recall,
    # which matters here since false negatives = missed failures)
    best_name, best_model, best_scores = (
        ("RandomForest", rf, rf_scores) if rf_scores["f1"] >= xgb_scores["f1"]
        else ("XGBoost", xgb, xgb_scores)
    )
    print(f"\nSelected best model: {best_name} (F1={best_scores['f1']:.4f})")

    best_model.fit(X, y)
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    joblib.dump({"model": best_model, "features": FEATURE_COLS, "name": best_name}, MODEL_PATH)
    print(f"Saved trained model to {MODEL_PATH}")


if __name__ == "__main__":
    main()
