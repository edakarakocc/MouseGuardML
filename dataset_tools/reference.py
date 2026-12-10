"""Sadece sabit SHA ile tanınan, salt hesaplama yapan özgün hücreleri çağırır."""

import hashlib
import json

import pandas as pd

FEATURES = (
    "movement_count",
    "total_time",
    "total_distance",
    "max_speed",
    "min_speed",
    "avg_speed",
    "straightness",
    "speed_std",
    "left_click_counts",
    "right_click_counts",
)
COLUMNS = ["label", *FEATURES]
MOVEMENT_COLUMNS = [*FEATURES[:8], "label"]
CELLS = {
    15: "03ade0b742e375253e9a0adce6fc02380c51652d4cbac9a19d5efdcce3d5b44b",
    18: "22ee3a630d748b2d186c754be94ba9a1a0fd1454fd1c9037492f8f7438b5e0d2",
    22: "676bbc8f5042f6d56e048c7e3182ec1f8423311de92a26a8e71cc2036a8a7fe7",
}


def load_cells(repo, indices=None):
    cells = json.loads((repo / "01_data_exploration.ipynb").read_bytes())["cells"]
    result = []
    for i in CELLS if indices is None else indices:
        signature = CELLS[i]
        source = "".join(cells[i]["source"])
        if hashlib.sha256(source.encode()).hexdigest() != signature:
            raise ValueError(f"Tanımsız akademik hücre: {i}")
        result.append(compile(source, f"01_data_exploration.ipynb#{i}", "exec"))
    return result


def calculate(cells, records, columns=COLUMNS):
    frame = pd.DataFrame(
        records,
        columns=[
            "label",
            "mousemove_times",
            "mousemove_total_behaviour",
            "total_behaviour",
        ],
    )
    env = {"pd": pd, "train_merged": frame, "test_merged": frame.iloc[:0].copy()}
    for cell in cells:
        exec(cell, env)
    return frame[columns]


def verify_original(repo, raw, cells):
    root = raw / "phase1"
    originals = []
    for split in ("train", "test"):
        records = {}
        for path in sorted((root / "annotations").glob(f"*/{split}")):
            for line in path.read_text().splitlines():
                if line.strip():
                    sid, label = line.split()
                    location = root / "data/mouse_movements" / path.parent.name / sid
                    records.setdefault(
                        sid,
                        dict(
                            json.loads(
                                (location / "mouse_movements.json").read_bytes()
                            ),
                            label=label,
                        ),
                    )
        actual = calculate(cells, list(records.values()))
        reference = pd.read_csv(repo / f"prepared_data/{split}.csv")
        pd.testing.assert_frame_equal(
            actual, reference, check_exact=False, rtol=1e-12, atol=1e-12
        )
        reference.index = pd.Index(records.keys(), name="session_id")
        originals.append(reference)
    return pd.concat(originals, verify_integrity=True)


def as_original(events, label):
    moves = [e for e in events if e.kind == "move"]
    clicks = {"left": "c(l)", "right": "c(r)", "middle": "c(m)"}
    return {
        "label": label,
        "mousemove_times": ",".join(str(e.t) for e in moves),
        "mousemove_total_behaviour": "".join(f"[{e.x},{e.y}]" for e in moves),
        "total_behaviour": "".join(
            clicks[e.button] for e in events if e.kind == "click"
        ),
    }
