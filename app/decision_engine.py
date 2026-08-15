"""
Loads the trained model and turns a metrics snapshot into a failure
probability + failover decision. This is the "Machine Learning Prediction
Model" + "Decision Engine" boxes from the architecture diagram.
"""

import os
import joblib
import pandas as pd

MODEL_PATH = os.path.join(
    os.path.dirname(__file__), "..", "models", "failure_model.pkl"
)
FAILOVER_THRESHOLD = 0.6  # configurable, per proposal section 7

# Hard thresholds representing a TRADITIONAL, reactive failover system: it
# only triggers once a server is already in clear distress, since it has
# no predictive capability. This is deliberately conservative/late -- that
# lateness is exactly what the AI approach is being compared against.
# Network latency (internet reachability) is intentionally excluded here:
# a traditional server-monitoring system watches the SERVER's own health,
# not general internet connectivity -- response_time_ms already captures
# "can't reach the server" (it falls back to a high value if the health
# check itself fails), which is the more relevant signal.
TRADITIONAL_THRESHOLDS = {
    "cpu_util": 90,
    "mem_util": 90,
    "response_time_ms": 1500,
    "error_rate_pct": 20,
}

_bundle = None


def _load_model():
    global _bundle
    if _bundle is None:
        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(
                f"No trained model at {MODEL_PATH}. Run ml/train_model.py first."
            )
        _bundle = joblib.load(MODEL_PATH)
    return _bundle


def score_metrics(metrics: dict) -> dict:
    """Returns {probability, should_failover, model_name}."""
    bundle = _load_model()
    model, features = bundle["model"], bundle["features"]

    row = pd.DataFrame([{k: metrics[k] for k in features}])
    proba = model.predict_proba(row)[0][1]  # probability of class "1" (failure)

    return {
        "probability": float(proba),
        "should_failover": bool(proba >= FAILOVER_THRESHOLD),
        "threshold": FAILOVER_THRESHOLD,
        "model_name": bundle["name"],
    }


def traditional_should_failover(metrics: dict) -> bool:
    """Simulates a traditional threshold-based failover system for direct
    comparison against the AI model, per proposal Section 12.1. Unlike the
    AI model, this only fires once a metric has already crossed a fixed,
    conservative danger line -- it cannot anticipate failure."""
    return (
        metrics["cpu_util"] > TRADITIONAL_THRESHOLDS["cpu_util"]
        or metrics["mem_util"] > TRADITIONAL_THRESHOLDS["mem_util"]
        or metrics["response_time_ms"] > TRADITIONAL_THRESHOLDS["response_time_ms"]
        or metrics["error_rate_pct"] > TRADITIONAL_THRESHOLDS["error_rate_pct"]
    )
