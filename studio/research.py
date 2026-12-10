"""Read-only contract for the published experiments and private trace files."""

import hashlib
import json
import os
from io import BytesIO
from pathlib import Path

import pandas as pd
import streamlit as st

from data import ROOT
from traces import make_trace

VARIANTS = {
    "v1_full_session": ("Tam oturum", "Full session"),
    "v2_window_2s": ("2 saniye", "2 seconds"),
    "v3_window_5s": ("5 saniye", "5 seconds"),
    "v4_window_10s": ("10 saniye", "10 seconds"),
    "v5_window_15s": ("15 saniye", "15 seconds"),
    "v6_window_30s": ("30 saniye", "30 seconds"),
    "v7_click_based": ("Tıklama öncesi", "Before click"),
}
SPLITS = {
    "train": ("Eğitim", "Train"),
    "validation": ("Doğrulama", "Validation"),
    "test": ("Test", "Test"),
}
CLASSES = {
    "human": ("İnsan", "Human"),
    "moderate_bot": ("Orta bot", "Moderate bot"),
    "advanced_bot": ("Gelişmiş bot", "Advanced bot"),
}
FEATURES = {
    "movement_count": ("Hareket sayısı", "Movement count"),
    "total_time": ("Hareket süresi (ms)", "Movement duration (ms)"),
    "total_distance": ("Toplam yol (kb)", "Path length (cu)"),
    "max_speed": ("En yüksek hız (kb/ms)", "Max speed (cu/ms)"),
    "min_speed": ("En düşük hız (kb/ms)", "Min speed (cu/ms)"),
    "avg_speed": ("Ortalama hız (kb/ms)", "Mean speed (cu/ms)"),
    "straightness": ("Doğrusallık", "Straightness"),
    "speed_std": ("Hız sapması (kb/ms)", "Speed deviation (cu/ms)"),
}
FULL = "v1_full_session"
SHORT = "v3_window_5s"
MODEL_VARIANT = "v5_window_15s"
CLICK = "v7_click_based"
WINDOWS = dict(zip(tuple(VARIANTS)[1:-1], (2, 5, 10, 15, 30), strict=True))


def root():
    return Path(os.getenv("MOUSEGUARD_RESEARCH_DIR", ROOT)).resolve()


@st.cache_data(max_entries=30, show_spinner=False)
def _read(path, modified, size, canonical_lf):
    payload = path.read_bytes()
    if canonical_lf:
        payload = payload.replace(b"\r\n", b"\n")
    return pd.read_csv(BytesIO(payload), float_precision="round_trip"), hashlib.sha256(
        payload
    ).hexdigest()


def _csv(path, *, canonical_lf=False):
    info = path.stat()
    return _read(path, info.st_mtime_ns, info.st_size, canonical_lf)


def summary(base):
    return _csv(base / "dataset_metadata/dataset_summary.csv")[0]


def features(base, variant, split):
    if variant not in VARIANTS or split not in SPLITS:
        raise ValueError("invalid experiment")
    data, digest = _csv(
        base / "datasets/ml_ready_8features" / variant / f"{split}.csv",
        canonical_lf=True,
    )
    if (
        tuple(data.columns) != (*FEATURES, "label")
        or not data.label.isin(CLASSES).all()
    ):
        raise ValueError("invalid feature schema")
    return data, digest


def linked(base, variant, split):
    frame, digest = features(base, variant, split)
    relative = f"datasets/{variant}/{split}_segments.csv"
    meta_path = base / "datasets/ml_ready_8features" / variant / "metadata.json"
    manifest_path = base / relative
    if not (meta_path.is_file() and manifest_path.is_file()):
        return None
    info = json.loads(meta_path.read_bytes())["splits"][split]
    trace, trace_digest = _csv(manifest_path)
    if (
        info["csv_sha256"] != digest
        or info["segment_manifest_sha256"] != trace_digest
        or info["segment_manifest"] != relative
        or info["rows"] != len(frame)
        or len(frame) != len(trace)
        or not frame.label.equals(trace.label)
        or not frame.movement_count.equals(trace.moves)
        or not trace.split.eq(split).all()
    ):
        raise ValueError("trace link verification failed")
    return trace.assign(feature_row=trace.index)


def inventory(base):
    return _csv(base / "dataset_metadata/session_manifest.csv")[0].query(
        "status == 'accepted'"
    )


def rejections(base):
    return _csv(base / "dataset_metadata/rejected_segments.csv")[0]


@st.cache_data(max_entries=12, show_spinner=False)
def _events(path, modified, size):
    return pd.read_csv(
        path, dtype={"timestamp_ms": "Int64", "x": "Int64", "y": "Int64"}
    )


def events(base, relative, session):
    directory = (base / "datasets/events").resolve()
    path = (base / "datasets" / relative).resolve()
    if not path.is_relative_to(directory) or not path.name.endswith(".csv.gz"):
        raise ValueError("invalid trajectory location")
    stat = path.stat()
    frame = _events(path, stat.st_mtime_ns, stat.st_size)
    if frame.empty or not frame.session_id.eq(session).all():
        raise ValueError("invalid trajectory session")
    return frame


def trace_for(base, row, title, *, variant=FULL):
    frame = events(base, row.events_file, row.session_id).iloc[
        int(row.first_row) : int(row.stop_row)
    ]
    moves = frame.loc[frame.event_type.eq("move"), ["x", "y", "timestamp_ms"]]
    if len(moves) != row.moves or moves.isna().any().any() or moves.empty:
        raise ValueError("invalid movement rows")
    start = int(row.start_ms)
    points = [
        (int(x), int(y), int(t) - start)
        for x, y, t in moves.itertuples(index=False, name=None)
    ]
    clicks = []
    if variant != CLICK:
        timed = frame.loc[
            frame.event_type.eq("click")
            & frame.button.isin(("left", "middle", "right")),
            ["x", "y", "timestamp_ms", "button"],
        ].dropna()
        clicks = [
            (int(x), int(y), int(t) - start, b)
            for x, y, t, b in timed.itertuples(index=False, name=None)
        ]
    return make_trace(
        title,
        "archive",
        points,
        clicks,
        unit="ms",
        ticks_per_second=1000,
        window_ms=int(row.end_ms) - start,
        label=row.label,
    )


def compare_rows(base, variant, split, phase):
    manifest = linked(base, variant, split)
    if manifest is None:
        return None
    filtered = manifest.loc[manifest.source_phase.eq(phase)]
    return filtered if not filtered.empty else None
