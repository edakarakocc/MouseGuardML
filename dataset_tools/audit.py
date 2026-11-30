"""Bütün ham JSON kayıtlarının sayımı ve kabul edilen olayların kaynak karşılaştırması."""

import csv
import gzip
import hashlib
from collections import Counter, defaultdict

from source import BUTTON, MOD, TOKEN, records
from validate import read_csv, require


def audit_sources(raw, data, meta):
    mapping = defaultdict(list)
    for item in read_csv(meta / "session_manifest.csv"):
        for ref in item["source_records"].split("|"):
            if ref:
                mapping[ref].append(item)
    result = []
    for phase in ("phase1", "phase2"):
        p1 = phase == "phase1"
        for path, line, record in records(raw / phase):
            ref = f"{path.relative_to(raw).as_posix()}#{line}"
            sessions = mapping[ref]
            require(bool(sessions), ref)
            clocks = record["mousemove_times"].removesuffix(",").split(",")
            stream = record["total_behaviour" if p1 else "mousemove_total_behaviour"]
            tokens = TOKEN.findall(stream)
            expected = []
            clock_index = 0
            counts = Counter()
            xs, ys = [], []
            signature = hashlib.sha256()
            origin = None
            for code, value in tokens:
                raw_t = ""
                if code == "m" or not p1:
                    raw_t = clocks[clock_index]
                    clock_index += 1
                counts[code] += 1
                if code == "m":
                    x, y = map(int, value.split(","))
                    xs.append(x)
                    ys.append(y)
                    t = int(raw_t)
                    if origin is None:
                        origin = t
                    signature.update(f"{x},{y},{t - origin}\n".encode())
                expected.append((code, value, raw_t))
            require(
                clock_index == len(clocks)
                and "".join(f"[{c}({v})]" for c, v in tokens) == stream,
                ref,
            )
            linked = set()
            for s in sessions:
                if s["status"] != "accepted":
                    continue
                with gzip.open(
                    data / s["events_file"], "rt", encoding="utf-8", newline=""
                ) as stream_file:
                    for e in csv.DictReader(stream_file):
                        i = int(e["source_event_index"])
                        require(i not in linked, ref)
                        linked.add(i)
                        code, value, raw_t = expected[i]
                        require(
                            e["source_value"] == value
                            and e["timestamp_raw"] == raw_t
                            and e["session_id"] == s["session_id"]
                            and e["label"] == s["label"]
                            and e["source_phase"] == phase
                            and not e["participant_id"],
                            ref,
                        )
                        if raw_t:
                            observed = int(e["timestamp_ms"])
                            require(
                                (
                                    observed % MOD
                                    if p1 or code.startswith("c")
                                    else observed
                                )
                                == int(raw_t),
                                ref,
                            )
                        else:
                            require(not e["timestamp_ms"], ref)
                        if code == "m" or (not p1 and code.startswith("c")):
                            require(f"{e['x']},{e['y']}" == value, ref)
                        if code.startswith("c"):
                            require(
                                e["button"] == BUTTON[value if p1 else code[1]], ref
                            )
            result.append(
                dict(
                    source_record=ref,
                    base_id=record["session_id"],
                    phase=phase,
                    events=len(expected),
                    linked_events=len(linked),
                    moves=counts["m"],
                    clicks=sum(n for k, n in counts.items() if k.startswith("c")),
                    scrolls=counts["s"],
                    keys=counts["k"],
                    raw_clock_count=len(clocks),
                    x_min=min(xs, default=""),
                    x_max=max(xs, default=""),
                    y_min=min(ys, default=""),
                    y_max=max(ys, default=""),
                    raw_trajectory_sha256=signature.hexdigest(),
                    statuses="|".join(sorted({s["status"] for s in sessions})),
                )
            )
    return result
