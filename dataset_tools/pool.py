"""Oturum envanteri, izlenebilir olay dosyaları ve gruplu veri ayrımı."""

import csv
import gzip
import hashlib
import io
import random
from collections import Counter, defaultdict

from source import (
    Event,
    annotations,
    parse_record,
    records,
    request_bounds,
    split_record,
)

SPLITS = ("train", "validation", "test")
EVENT_FIELDS = [
    "session_id",
    "participant_id",
    "source_phase",
    "label",
    "source_event_index",
    "event_type",
    "x",
    "y",
    "timestamp_ms",
    "timestamp_raw",
    "button",
    "source_value",
]
SESSION_FIELDS = [
    "session_id",
    "base_id",
    "participant_id",
    "source_phase",
    "label",
    "status",
    "source_records",
    "annotations",
    "collection_id",
    "request_start_ms",
    "request_last_ms",
    "events_file",
    "moves",
    "trajectory_sha256",
]


def write_events(path, session, events):
    path.parent.mkdir(parents=True, exist_ok=True)
    with (
        path.open("wb") as binary,
        gzip.GzipFile(
            filename="", mode="wb", fileobj=binary, mtime=0, compresslevel=4
        ) as gz,
    ):
        with io.TextIOWrapper(gz, encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(EVENT_FIELDS)
            prefix = [
                session["session_id"],
                "",
                session["source_phase"],
                session["label"],
            ]
            writer.writerows([*prefix, *e] for e in events)


def read_events(path):
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != EVENT_FIELDS:
            raise ValueError(path)
        return [
            Event(
                int(r["source_event_index"]),
                r["event_type"],
                int(r["x"]) if r["x"] else None,
                int(r["y"]) if r["y"] else None,
                int(r["timestamp_ms"]) if r["timestamp_ms"] else None,
                r["timestamp_raw"],
                r["button"],
                r["source_value"],
            )
            for r in reader
        ]


def build_pool(raw, out):
    inventory = []
    archive_counts = {}
    for phase in ("phase1", "phase2"):
        root = raw / phase
        p1 = phase == "phase1"
        labels, refs = annotations(root)
        logs = request_bounds(root)
        lookup = defaultdict(list)
        for sid in labels:
            lookup[sid if p1 else sid.rsplit("_", 1)[0]].append(sid)
        seen = {}
        indexed = defaultdict(list)
        raw_count = 0
        for path, line, rec in records(root):
            raw_count += 1
            base = rec["session_id"]
            ref = f"{path.relative_to(raw).as_posix()}#{line}"
            if base in seen:
                # In this pinned release only byte-identical Phase 1 human copies recur.
                if (
                    not p1
                    or seen[base] != hashlib.sha256(path.read_bytes()).hexdigest()
                ):
                    raise ValueError("Conflicting raw record: " + base)
                for item in indexed[base]:
                    item["source_records"] += "|" + ref
                continue
            seen[base] = hashlib.sha256(path.read_bytes()).hexdigest() if p1 else None
            keys = lookup.get(base, [])
            bounds = logs.get(base, [])
            buckets = {}
            reason = ""
            if keys:
                try:
                    buckets = split_record(parse_record(rec, phase, bounds), bounds, p1)
                except ValueError as error:
                    reason = str(error)
            for sid in keys or [base]:
                idx = 0 if p1 or not keys else int(sid.rsplit("_", 1)[1])
                ann = labels.get(sid, set())
                label = next(iter(ann)) if len(ann) == 1 else ""
                item = dict(
                    session_id=f"{phase}/{sid}",
                    base_id=base,
                    participant_id="",
                    source_phase=phase,
                    label=label,
                    source_records=ref,
                    annotations="|".join(refs.get(sid, [])),
                    collection_id=rec.get("unique_id", ""),
                )
                indexed[base].append(item)
                inventory.append(item)
                if idx < len(bounds):
                    item["request_start_ms"], item["request_last_ms"] = bounds[idx]
                ev = buckets.get(idx, [])
                clock = [e.t for e in ev if e.t is not None]
                moves = [e for e in ev if e.kind == "move"]
                item["moves"] = len(moves) if ev else ""
                if not keys:
                    status = "no_official_annotation"
                elif not label:
                    status = "conflicting_labels"
                elif (
                    not p1
                    and label
                    != {
                        "humans": "human",
                        "advanced_bots": "advanced_bot",
                        "moderate_bots": "moderate_bot",
                    }[path.stem.removeprefix("mouse_movements_")]
                ):
                    status = "source_label_conflict"
                elif reason:
                    status = reason
                elif not moves:
                    status = "no_linked_moves"
                elif any(b < a for a, b in zip(clock, clock[1:])):
                    status = "clock_reversal"
                elif len({e.t for e in moves}) < 3:
                    status = "insufficient_positive_deltas"
                else:
                    status = "accepted"
                    signature = hashlib.sha256()
                    for e in moves:
                        signature.update(f"{e.x},{e.y},{e.t - moves[0].t}\n".encode())
                    item["trajectory_sha256"] = signature.hexdigest()
                    item["events_file"] = f"events/{phase}/{sid}.csv.gz"
                    write_events(out / item["events_file"], item, ev)
                item["status"] = status
        for base in sorted(lookup.keys() - seen.keys()):
            for sid in lookup[base]:
                inventory.append(
                    dict(
                        session_id=f"{phase}/{sid}",
                        base_id=base,
                        source_phase=phase,
                        label="|".join(sorted(labels[sid])),
                        annotations="|".join(refs[sid]),
                        status="annotation_without_raw",
                    )
                )
        archive_counts[phase] = dict(
            files=sum(p.is_file() for p in root.rglob("*")),
            raw_records=raw_count,
            unique_base_ids=len(seen),
            annotation_rows=sum(map(len, refs.values())),
            annotated_sessions=len(labels),
            duplicate_raw_records=raw_count - len(seen),
        )
    return sorted(inventory, key=lambda r: r["session_id"]), archive_counts


def assign_split(accepted):
    parent = {}

    def leader(k):
        while k in parent:
            k = parent[k]
        return k

    owners = {}
    for r in accepted:
        sid = r["session_id"]
        for field in (
            "base_id",
            "collection_id",
            "trajectory_sha256",
            "participant_id",
        ):
            value = r.get(field)
            if value:
                key = (field, str(value))
                first = owners.setdefault(key, sid)
                a, b = leader(first), leader(sid)
                if a != b:
                    parent[max(a, b)] = min(a, b)
    groups = defaultdict(list)
    for r in accepted:
        groups[leader(r["session_id"])].append(r)
    rng = random.Random(42)
    order = list(groups)
    rng.shuffle(order)
    order.sort(key=lambda g: -len(groups[g]))
    sizes = Counter((r["source_phase"], r["label"]) for r in accepted)
    achieved = {s: Counter() for s in SPLITS}
    assignment = {}
    for group in order:
        members = groups[group]
        vector = Counter((r["source_phase"], r["label"]) for r in members)

        # Minimize the incremental squared error against phase/class target counts.
        def cost(i):
            split, ratio = SPLITS[i], (0.70, 0.15, 0.15)[i]
            return sum(
                n * (2 * (achieved[split][k] - sizes[k] * ratio) + n)
                for k, n in vector.items()
            )

        target = SPLITS[min(range(3), key=cost)]
        achieved[target].update(vector)
        for r in members:
            assignment[r["session_id"]] = (group, target)
    return assignment
