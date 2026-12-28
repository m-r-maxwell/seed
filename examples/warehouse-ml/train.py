"""Fit logistic regression using NumPy (already a Seed dependency)."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
FEATURE_NAMES = ("distance_km", "backlog_orders", "economy", "express")


def load(path):
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    x = np.array([[float(r["distance_km"]), float(r["backlog_orders"]),
                   int(r["service_tier"] == "economy"), int(r["service_tier"] == "express")]
                  for r in rows], dtype=float)
    y = np.array([int(r["late_delivery"]) for r in rows])
    if not len(rows) or not np.isin(y, [0, 1]).all():
        raise ValueError("expected nonempty binary labels")
    return x, y


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -40, 40)))


def fit(x, y):
    # Fit preprocessing on training data only. Standard is the reference tier.
    mean = x.mean(axis=0)
    scale = x.std(axis=0)
    scale[scale == 0] = 1
    design = np.column_stack((np.ones(len(x)), (x - mean) / scale))
    weights = np.zeros(design.shape[1])
    for _ in range(2000):
        weights -= 0.15 * (design.T @ (sigmoid(design @ weights) - y)) / len(y)
    return mean, scale, weights


def score(x, model):
    mean, scale, weights = model
    return sigmoid(weights[0] + ((x - mean) / scale) @ weights[1:])


def average_precision(y, scores):
    # Group tied scores; constant predictions score exactly the positive rate.
    if y.sum() == 0:
        return None
    order = np.argsort(-scores, kind="stable")
    actual, sorted_scores = y[order], scores[order]
    ends = np.r_[np.flatnonzero(sorted_scores[:-1] != sorted_scores[1:]), len(y) - 1]
    tp = np.cumsum(actual)[ends]
    precision = tp / (ends + 1)
    recall = tp / y.sum()
    return float(np.sum(np.diff(np.r_[0, recall]) * precision))


def metrics(y, scores, threshold=0.5):
    p = scores >= threshold
    tp = int(((y == 1) & p).sum())
    fp = int(((y == 0) & p).sum())
    tn = int(((y == 0) & ~p).sum())
    fn = int(((y == 1) & ~p).sum())
    return {"accuracy": (tp + tn) / len(y), "recall": tp / (tp + fn) if tp + fn else None,
            "precision": tp / (tp + fp) if tp + fp else None,
            "average_precision": average_precision(y, scores),
            "tn": tn, "fp": fp, "fn": fn, "tp": tp}


def evaluate(folder):
    x_train, y_train = load(folder / "train.csv")
    x_test, y_test = load(folder / "test.csv")
    model = fit(x_train, y_train)
    # Majority baseline is always on time for this deliberately imbalanced example.
    baseline = np.full(len(y_test), y_train.mean())
    return {"train_rows": len(y_train), "test_rows": len(y_test),
            "train_late_rate": float(y_train.mean()), "test_late_rate": float(y_test.mean()),
            "majority_baseline": metrics(y_test, baseline),
            "logistic_regression": metrics(y_test, score(x_test, model)),
            "threshold": 0.5,
            "standardized_weights": dict(zip(("intercept", *FEATURE_NAMES),
                                             model[2].tolist()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=HERE / "output")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.data), indent=2))


if __name__ == "__main__":
    main()
