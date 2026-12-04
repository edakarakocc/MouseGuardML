"""Yerel teslimatın bağımsız bütünlük ve sızıntı kontrolleri."""

import csv
import json
import math
from bisect import bisect_left
from collections import defaultdict

from pool import SPLITS, read_events
from reference import COLUMNS
from segments import CLICK, FIELDS, FULL, VARIANTS, WINDOWS
from source import LABELS


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def require(ok, detail):
    if not ok:
        raise ValueError(f"Doğrulama başarısız: {detail}")


def validate(data, meta, raw):
    sessions = {
        r["session_id"]: r
        for r in read_csv(meta / "session_manifest.csv")
        if r["status"] == "accepted"
    }
    split_rows = read_csv(meta / "split_manifest.csv")
    assignments = {r["session_id"]: r for r in split_rows}
    require(
        len(split_rows) == len(assignments) and sessions.keys() == assignments.keys(),
        "ana manifest",
    )
    for field in (
        "base_id",
        "participant_id",
        "collection_id",
        "trajectory_sha256",
        "group_id",
    ):
        owners = defaultdict(set)
        for sid, s in sessions.items():
            val = assignments[sid][field] if field == "group_id" else s[field]
            if val:
                owners[val].add(assignments[sid]["split"])
        require(all(len(x) == 1 for x in owners.values()), field)
    index = defaultdict(list)
    totals = {}
    for variant in VARIANTS:
        all_ids = set()
        metadata = json.loads((data / variant / "metadata.json").read_bytes())
        for split in SPLITS:
            path = data / variant / f"{split}_segments.csv"
            with path.open(encoding="utf-8") as stream:
                require(next(csv.reader(stream)) == FIELDS, path)
            samples = read_csv(path)
            totals[variant, split] = len(samples)
            feats = data / variant / f"{split}.csv"
            require(feats.is_file() == metadata["feature_csv"], feats)
            if feats.exists():
                with feats.open(encoding="utf-8") as stream:
                    reader = csv.DictReader(stream)
                    require(reader.fieldnames == COLUMNS, feats)
                    values = list(reader)
                require(len(values) == len(samples), feats)
                for f, r in zip(values, samples):
                    require(
                        f["label"] == r["label"]
                        and all(math.isfinite(float(f[k])) for k in COLUMNS[1:])
                        and float(f["total_time"]) >= 0
                        and int(f["movement_count"]) == int(r["moves"]),
                        feats,
                    )
            for r in samples:
                sid = r["session_id"]
                require(r["sample_id"] not in all_ids, "tekrar")
                all_ids.add(r["sample_id"])
                require(
                    assignments[sid]["split"] == r["split"] == split
                    and assignments[sid]["group_id"] == r["group_id"],
                    "ayrım/grup",
                )
                require(
                    r["label"] == sessions[sid]["label"] in LABELS
                    and r["events_file"] == sessions[sid]["events_file"]
                    and r["source_phase"] == sessions[sid]["source_phase"],
                    "kaynak",
                )
                index[sid].append((variant, r))
    for sid, samples in index.items():
        session = sessions[sid]
        for ref in session["source_records"].split("|"):
            require((raw / ref.rsplit("#", 1)[0]).is_file(), ref)
        events = read_events(data / session["events_file"])
        move_ids = [i for i, e in enumerate(events) if e.kind == "move"]
        clicks = [i for i, e in enumerate(events) if e.kind == "click"]
        require(all(a.index < b.index for a, b in zip(events, events[1:])), sid)
        clocks = [e.t for e in events if e.t is not None]
        require(all(a <= b for a, b in zip(clocks, clocks[1:])), sid)
        previous_end = {}
        for v, r in samples:
            a, b = int(r["start_ms"]), int(r["end_ms"])
            lo, hi = int(r["first_row"]), int(r["stop_row"])
            require(0 <= lo < hi <= len(events) and a <= b, r["sample_id"])
            ids = move_ids[bisect_left(move_ids, lo) : bisect_left(move_ids, hi)]
            require(len(ids) == int(r["moves"]), r["sample_id"])
            if v == FULL:
                require(lo == 0 and hi == len(events), sid)
            else:
                require(
                    len(ids) >= 20
                    and len({events[i].t for i in ids}) >= 3
                    and a <= events[ids[0]].t <= events[ids[-1]].t < b,
                    r["sample_id"],
                )
            if v in WINDOWS:
                require(b - a == WINDOWS[v] * 1000 and a >= previous_end.get(v, a), sid)
                previous_end[v] = b
            elif v == CLICK:
                t = int(r["trigger_row"])
                require(
                    events[t].button == "left"
                    and events[t].t == b
                    and b - a <= 5000
                    and hi <= t,
                    sid,
                )
                j = bisect_left(clicks, t)
                require(j == 0 or lo > clicks[j - 1], sid)
    require(set(index) == set(sessions), "eksik tam oturum")
    for r in read_csv(meta / "dataset_summary.csv"):
        require(totals[r["variant"], r["split"]] == int(r["samples"]), "özet")
    return {
        "sessions": len(sessions),
        "segment_rows": sum(totals.values()),
        "group_intersections": 0,
    }
