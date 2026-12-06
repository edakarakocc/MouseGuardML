"""Validated display contract for local research and optimization reports."""

import json
import os
from math import isfinite
from pathlib import Path

from research import CLASSES, VARIANTS

ALGORITHMS = ("Random Forest", "SVM", "KNN", "Gradient Boosting")
REPORT_PATH = Path(__file__).resolve().with_name("academic_results.json")
METRICS = {
    "accuracy": "Accuracy",
    "macro_f1": "Macro F1",
    "precision": "Precision",
    "recall": "Recall",
    "training_seconds": "Training time",
    "roc_auc": "ROC AUC",
}


def number(value, high=float("inf")):
    return type(value) in (int, float) and isfinite(value) and 0 <= value <= high


def metrics(data):
    return (
        isinstance(data, dict)
        and bool(data)
        and all(
            key in METRICS
            and number(value, float("inf") if key == "training_seconds" else 1)
            for key, value in data.items()
        )
    )


def confusion(data):
    if data is None:
        return True
    if not isinstance(data, dict):
        return False
    labels, counts = data.get("labels"), data.get("counts")
    return (
        isinstance(labels, list)
        and len(labels) == len(CLASSES)
        and all(isinstance(x, str) for x in labels)
        and set(labels) == set(CLASSES)
        and isinstance(counts, list)
        and len(counts) == len(labels)
        and all(
            isinstance(row, list)
            and len(row) == len(labels)
            and all(type(x) is int and 0 <= x <= 10**9 for x in row)
            for row in counts
        )
    )


def params(data, *, importance=False):
    return isinstance(data, dict) and all(
        isinstance(k, str)
        and (
            number(v, 1)
            if importance
            else type(v) in (str, bool) or isinstance(v, (int, float)) and isfinite(v)
        )
        for k, v in data.items()
    )


def model_row(row):
    return (
        row.get("split") in ("train", "validation", "test")
        and metrics(row.get("metrics"))
        and confusion(row.get("confusion"))
    )


def study_row(row):
    trials = row.get("trials")
    if not (
        row.get("direction") in ("maximize", "minimize")
        and isinstance(row.get("metric"), str)
        and isinstance(trials, list)
        and trials
        and params(row.get("parameter_importance", {}), importance=True)
        and all(k not in row or metrics(row[k]) for k in ("before", "after"))
    ):
        return False
    if not all(
        isinstance(t, dict)
        and type(t.get("number")) is int
        and t["number"] >= 0
        and type(t.get("value")) in (int, float)
        and isfinite(t["value"])
        and params(t.get("params"))
        for t in trials
    ):
        return False
    return len({t["number"] for t in trials}) == len(trials)


def read_results(variable, key):
    source = os.getenv(variable, str(REPORT_PATH))
    if not source:
        return []
    with Path(source).open(encoding="utf-8") as stream:
        data = stream.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError("report size")
    payload = json.loads(data)
    check = model_row if key == "runs" else study_row
    if (
        not isinstance(payload, dict)
        or payload.get("schema") != 1
        or not isinstance(payload.get(key), list)
    ):
        raise ValueError("report schema")
    rows = payload[key]
    for row in rows:
        if (
            not isinstance(row, dict)
            or row.get("dataset") not in tuple(VARIANTS)
            or row.get("algorithm") not in ALGORITHMS
            or not check(row)
        ):
            raise ValueError("invalid report row")
    if key == "runs":
        identities = {(r["dataset"], r["algorithm"], r["split"]) for r in rows}
        if len(identities) != len(rows):
            raise ValueError("duplicate dataset, algorithm and split")
    return rows
