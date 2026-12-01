"""Phase 1 provenance and lossless event transport for the visualizer."""

import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path

from data import CLASSES, ROOT, SPLITS
from traces import make_trace

GROUPS = ("humans_and_advanced_bots", "humans_and_moderate_bots")
SESSION = re.compile(r"[a-zA-Z0-9_-]{1,64}")
XY = re.compile(r"\[(-?\d+),(-?\d+)\]")
ACTION = re.compile(r"\[(m|c|s)\(([^()\[\]]*)\)\]")
BUTTONS = {"l": "left", "r": "right", "m": "middle"}
EVIDENCE = ("movement_count", "total_time", "left_click_counts", "right_click_counts")


def phase1_root():
    location = Path(
        os.getenv("MOUSEGUARD_DATA_DIR") or ROOT / "web_bot_detection_dataset"
    )
    return (location / "phase1").resolve()


def raw_path(root, group, session):
    if group not in GROUPS or not SESSION.fullmatch(session):
        raise ValueError("Geçersiz ham veri tanımlayıcısı.")
    path = (
        root / "data" / "mouse_movements" / group / session / "mouse_movements.json"
    ).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Oturum yolu Faz 1 dizininin dışında.")
    return path


def read_raw(path, session):
    with path.open("rb") as file:
        raw = file.read(3_000_001)
    if len(raw) > 3_000_000:
        raise ValueError("Ham hareket dosyası boyut sınırını aşıyor.")
    document = json.loads(raw)
    fields = ("total_behaviour", "mousemove_times", "mousemove_total_behaviour")
    if (
        not isinstance(document, dict)
        or document.get("session_id") != session
        or not all(isinstance(document.get(key), str) for key in fields)
    ):
        raise ValueError("Ham JSON yapısı veya oturum kimliği geçersiz.")
    return document


def annotations(root, split):
    ordered = {}
    conflicts = set()
    for group in GROUPS:
        file = (root / "annotations" / group / split.lower()).resolve()
        if not file.is_relative_to(root):
            raise ValueError("Anotasyon yolu Faz 1 dizininin dışında.")
        with file.open(encoding="utf-8-sig") as source:
            for line in source:
                if not line.strip():
                    continue
                parts = line.split()
                if (
                    len(parts) != 2
                    or not SESSION.fullmatch(parts[0])
                    or parts[1] not in CLASSES
                ):
                    raise ValueError(f"{split} anotasyon satırı geçersiz.")
                session, label = parts
                if session in ordered and ordered[session][0] != label:
                    conflicts.add(session)
                ordered.setdefault(session, (label, group))
    return ordered, conflicts


def source_signature(document):
    # Provenance evidence only. Studio consumes the academic feature vector as exported.
    times = document["mousemove_times"].removesuffix(",")
    first, separator, _ = times.partition(",")
    last = times.rsplit(",", 1)[-1]
    if not (separator and first.isdecimal() and last.isdecimal()):
        raise ValueError("Kaynak zaman dizisi doğrulanamadı.")
    behaviour = document["total_behaviour"]
    return (
        times.count(",") + 1,
        int(last) - int(first),
        behaviour.count("c(l)"),
        behaviour.count("c(r)"),
    )


def find_evidence(root, session, preferred_group):
    group_used = None
    signature = None
    previous = None
    for group in (
        preferred_group,
        *(group for group in GROUPS if group != preferred_group),
    ):
        path = raw_path(root, group, session)
        if not path.is_file():
            continue
        document = read_raw(path, session)
        digest = hashlib.sha256(json.dumps(document, sort_keys=True).encode()).digest()
        if previous is not None and previous != digest:
            raise ValueError("Aynı kimliğin iki farklı ham kaydı var.")
        if group_used is None:
            group_used, signature = group, source_signature(document)
        previous = digest
    if group_used is None:
        raise FileNotFoundError("Ham oturum dosyası bulunamadı.")
    return group_used, signature


def map_sessions(root, frame):
    """Require annotation order, label and unique matching raw evidence per split."""
    per_split = {split: annotations(root, split) for split in SPLITS}
    overlap = set(per_split["Train"][0]) & set(per_split["Test"][0])
    verified = {}
    for split, (ordered, conflicts) in per_split.items():
        table = frame[frame["split"] == split]
        if len(table) != len(ordered):
            continue
        signatures = {}
        for session, (label, group) in ordered.items():
            try:
                found_group, signature = find_evidence(root, session, group)
            except (OSError, ValueError):
                continue
            signatures[session] = (label, found_group, signature)
        multiplicities = Counter((label, sig) for label, _, sig in signatures.values())
        for row, session in zip(table.to_dict("records"), ordered):
            if session in overlap or session in conflicts or session not in signatures:
                continue
            label, group, actual = signatures[session]
            expected = tuple(row[field] for field in EVIDENCE)
            if (
                label == row["label"]
                and actual == expected
                and multiplicities[label, actual] == 1
            ):
                verified[(split, row["row"])] = (session, group)
    return verified


def parse_trace(document, title):
    xy = document["mousemove_total_behaviour"]
    coords = [(int(match[1]), int(match[2])) for match in XY.finditer(xy)]
    if not coords or XY.sub("", xy):
        raise ValueError("Ham koordinat dizisi geçersiz.")
    source_times = [
        int(time) for time in document["mousemove_times"].removesuffix(",").split(",")
    ]
    if len(coords) != len(source_times) or min(source_times) < 0:
        raise ValueError("Ham koordinat ve zaman dizileri eşleşmiyor.")
    points = []
    elapsed = backsteps = 0
    for index, ((x, y), timestamp) in enumerate(zip(coords, source_times)):
        delta = timestamp - source_times[max(0, index - 1)]
        backsteps += delta < 0
        elapsed += max(0, delta)
        points.append((x, y, elapsed))
    # Phase 1 clicks have a sequence position, without coordinates or a timestamp of their own.
    clicks = []
    behaviour = document["total_behaviour"]
    matched = list(ACTION.finditer(behaviour))
    movement_position = -1
    consistent = not ACTION.sub("", behaviour)
    for token in matched:
        event, value = token.groups()
        if event == "m":
            movement_position += 1
            if (
                movement_position >= len(coords)
                or value
                != f"{coords[movement_position][0]},{coords[movement_position][1]}"
            ):
                consistent = False
        elif event == "c" and value in BUTTONS and movement_position >= 0:
            clicks.append(
                (*points[min(movement_position, len(points) - 1)], BUTTONS[value])
            )
    aligned = consistent and movement_position + 1 == len(points)
    counts = tuple(behaviour.count(f"c({button})") for button in ("l", "r"))
    trace = make_trace(
        title, "archive", points, clicks if aligned else (), click_counts=counts
    )
    return trace, tuple(source_times), backsteps
