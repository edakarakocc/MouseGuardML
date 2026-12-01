"""Arşiv doğrulama, anotasyon ve olay biçimi dönüştürme yardımcıları."""

import csv
import hashlib
import json
import re
import zipfile
from collections import defaultdict
from datetime import datetime
from functools import lru_cache
from typing import NamedTuple

ARCHIVE_SHA = "6df794c274120d2503d496ca88dc4fce17d75b3d8d3be55b2c91011a347b239e"
LABELS = ("human", "moderate_bot", "advanced_bot")
MOD = 10**9
GAP = 1_800_000
TOKEN = re.compile(r"\[([a-z]+)\(([^()]*)\)\]")
LOG = re.compile(rb'\[([^\]]+)\] "[^"]*" \S+ \S+ "[^"]*" ([a-z0-9]+) ')
BUTTON = {"l": "left", "r": "right", "m": "middle", "u": "unknown"}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def extract(archive, raw):
    if digest(archive) != ARCHIVE_SHA:
        raise ValueError("Arşiv sürümü veya SHA-256 farklı.")
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError("ZIP CRC hatası")
        for info in z.infolist():
            if info.is_dir():
                continue
            dest = raw / info.filename
            if not dest.resolve().is_relative_to(raw.resolve()):
                raise ValueError(info.filename)
            data = z.read(info)
            if dest.exists():
                if dest.read_bytes() != data:
                    raise ValueError(f"Mevcut ham dosya farklı: {dest}")
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as stream:
                    stream.write(data)


def annotations(root):
    labels = defaultdict(set)
    sources = defaultdict(list)
    for path in sorted((root / "annotations").rglob("*")):
        if path.is_file():
            for line_no, line in enumerate(path.read_text().splitlines(), 1):
                if line.strip():
                    sid, label = line.split()
                    if label not in LABELS:
                        raise ValueError(label)
                    labels[sid].add(label)
                    sources[sid].append(
                        f"{path.relative_to(root).as_posix()}#{line_no}"
                    )
    return labels, sources


@lru_cache(maxsize=32768)
def apache_ms(stamp):
    return (
        int(datetime.strptime(stamp.decode(), "%d/%b/%Y:%H:%M:%S %z").timestamp())
        * 1000
    )


def request_bounds(root):
    requests = defaultdict(set)
    for path in sorted((root / "data/web_logs").rglob("*.log")):
        with path.open("rb") as stream:
            for line in stream:
                if match := LOG.search(line):
                    requests[match[2].decode()].add(apache_ms(match[1]))
    result = {}
    for base, stamps in requests.items():
        spans = []
        for t in sorted(stamps):
            if not spans or t - spans[-1][1] >= GAP:
                spans.append([t, t])
            else:
                spans[-1][1] = t
        result[base] = spans
    return result


class Event(NamedTuple):
    index: int
    kind: str
    x: int | None
    y: int | None
    t: int | None
    raw: str
    button: str
    value: str


def expand(raw, anchor):
    # Restore only the omitted decimal prefix. Preserve all observed low digits.
    return raw + ((anchor - raw + MOD // 2) // MOD) * MOD


def parse_record(rec, phase, bounds):
    p1 = phase == "phase1"
    times = rec["mousemove_times"].removesuffix(",").split(",")
    timeline = rec["total_behaviour" if p1 else "mousemove_total_behaviour"]
    if not bounds:
        raise ValueError("no_request_anchor")
    if p1 and len(bounds) != 1:
        raise ValueError("ambiguous_phase1_request_session")
    events = []
    pos = clock = 0
    coords = []
    for match in TOKEN.finditer(timeline):
        if match.start() != pos:
            raise ValueError("malformed_token")
        pos = match.end()
        code, value = match.groups()
        x = y = t = None
        raw = button = ""
        if code == "m":
            kind = "move"
            x, y = map(int, value.split(","))
            if p1:
                coords.append(f"[{value}]")
        elif code == "c" or code in ("cl", "cr", "cm", "cu"):
            kind = "click"
            button = BUTTON[value if p1 else code[1]]
            if not p1:
                x, y = map(int, value.split(","))
        elif code in ("s", "k"):
            kind = {"s": "scroll", "k": "key"}[code]
        else:
            raise ValueError("unknown_event")
        if not p1 or kind == "move":
            if clock >= len(times) or not times[clock].isdigit():
                raise ValueError("missing_or_invalid_clock")
            raw = times[clock]
            clock += 1
            if p1:
                t = expand(int(raw), bounds[0][0])
            elif kind == "click":
                # Exactly one epoch expansion must fall inside a request session.
                candidates = {
                    expand(int(raw), a)
                    for a, b in bounds
                    if a - 1000 <= expand(int(raw), a) < b + GAP
                }
                if len(candidates) != 1 or len(raw) != 9:
                    raise ValueError("ambiguous_click_clock")
                t = candidates.pop()
            elif len(raw) == 13:
                t = int(raw)
            else:
                raise ValueError("invalid_epoch_clock")
        events.append(Event(len(events), kind, x, y, t, raw, button, value))
    if pos != len(timeline) or clock != len(times):
        raise ValueError("unpaired_events")
    if p1 and "".join(coords) != rec["mousemove_total_behaviour"]:
        raise ValueError("coordinate_order_mismatch")
    return events


def split_record(events, spans, p1):
    buckets = defaultdict(list)
    for e in events:
        if e.t is None and p1:
            buckets[0].append(e)
            continue
        hits = [i for i, (a, b) in enumerate(spans) if a - 1000 <= e.t < b + GAP]
        if len(hits) != 1:
            raise ValueError("event_outside_unique_request_session")
        buckets[hits[0]].append(e)
    return buckets


def records(root):
    for path in sorted((root / "data/mouse_movements").rglob("*.json")):
        if root.name == "phase1":
            yield path, 1, json.loads(path.read_bytes())
        else:
            with path.open("rb") as stream:
                for n, line in enumerate(stream, 1):
                    yield path, n, json.loads(line)


def rows(path, fields, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(values)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
