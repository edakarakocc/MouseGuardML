"""Select and verify original bot windows from the model's held-out split."""

from math import isclose
from random import choice

import research as data
from inference import WINDOW_MS, capture_features

BOT_LABELS = ("moderate_bot", "advanced_bot")
SPLIT = "test"
TOLERANCE = 1e-12


def archive_rows(base):
    if not (base / "datasets/events").is_dir():
        return None
    return data.linked(base, data.MODEL_VARIANT, SPLIT)


def select_index(rows, label, previous):
    if label not in BOT_LABELS:
        raise ValueError("Invalid bot class")
    candidates = rows.index[rows.label.eq(label)].tolist()
    if not candidates:
        raise ValueError("No archive windows for the bot class")
    if len(candidates) > 1 and previous in candidates:
        candidates.remove(previous)
    return choice(candidates)


def verify_case(base, row):
    """Return the original move triples and recomputed feature values."""
    variant = data.MODEL_VARIANT
    trace = data.trace_for(base, row, "", variant=variant)
    if trace.window_ms != WINDOW_MS:
        raise ValueError("Unexpected archive window duration")
    values = capture_features(trace.points).iloc[0].to_dict()
    frame, _ = data.features(base, variant, SPLIT)
    recorded = frame.loc[row.feature_row]
    if recorded.label != row.label or not all(
        isclose(values[name], recorded[name], rel_tol=TOLERANCE, abs_tol=TOLERANCE)
        for name in data.FEATURES
    ):
        raise ValueError("Archive features do not match the held-out row")
    return trace.points, values
