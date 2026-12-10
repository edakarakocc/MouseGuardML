"""Sabit segmentleri Eda'nın özgün hareket hücreleriyle yerel CSV'lere aktarır."""

import argparse
import hashlib
import json
import tempfile
from itertools import groupby
from pathlib import Path

import numpy as np
import pandas as pd

from pool import SPLITS, read_events
from reference import (
    CELLS,
    MOVEMENT_COLUMNS,
    as_original,
    calculate,
    load_cells,
    verify_original,
)
from segments import CLICK, FULL, VARIANTS
from source import digest, write_json
from validate import read_csv, require, validate

REPO = Path(__file__).resolve().parents[1]
FOLDER = "ml_ready_8features"
MOVEMENT_CELLS = (15, 18)
# Ana ayrım ve yol sırasına göre 21 özgün segment manifestinin birleşik SHA-256 değeri.
MANIFEST_SHA = "940e659ec90d8fd7c5802e22b1836c02143127c80adf2654b81570457a280ee6"


def check_inputs(repo):
    meta, data = repo / "dataset_metadata", repo / "datasets"
    inventory = meta / "file_inventory.csv"
    for row in read_csv(inventory):
        path = repo / row["path"]
        require(digest(path) == row["sha256"], path)
    manifests = {
        (v, s): data / v / f"{s}_segments.csv" for v in VARIANTS for s in SPLITS
    }
    fingerprint = hashlib.sha256()
    for path in [meta / "split_manifest.csv", *sorted(manifests.values())]:
        fingerprint.update(path.read_bytes())
    require(
        fingerprint.hexdigest() == MANIFEST_SHA,
        "Sabit oturum ayrımı veya segment manifestleri",
    )
    checks = validate(data, meta, repo / "raw_data")
    require(
        checks == {"sessions": 265, "segment_rows": 51926, "group_intersections": 0},
        checks,
    )
    return manifests


def common_phase2(manifests):
    common = {}
    for split in SPLITS:
        populations = [
            {
                r["session_id"]
                for r in read_csv(manifests[v, split])
                if r["source_phase"] == "phase2"
            }
            for v in VARIANTS
        ]
        common[split] = sorted(set.intersection(*populations))
    return common


def compare_values(actual, expected):
    pd.testing.assert_frame_equal(
        actual[MOVEMENT_COLUMNS].reset_index(drop=True),
        expected[MOVEMENT_COLUMNS].reset_index(drop=True),
        check_exact=False,
        rtol=1e-12,
        atol=1e-12,
    )


def export_split(repo, folder, variant, split, manifest, cells, original, common_ids):
    samples = read_csv(manifest)
    csv_path = folder / f"{split}.csv"
    with csv_path.open("x", encoding="utf-8", newline="") as stream:
        pd.DataFrame(columns=MOVEMENT_COLUMNS).to_csv(
            stream, index=False, lineterminator="\n"
        )
        for filename, group in groupby(samples, key=lambda r: r["events_file"]):
            events = read_events(repo / "datasets" / filename)
            records = []
            for r in group:
                segment = events[int(r["first_row"]) : int(r["stop_row"])]
                moves = [e for e in segment if e.kind == "move"]
                require(
                    len(moves) == int(r["moves"])
                    and all(
                        e.x is not None and e.y is not None and e.t is not None
                        for e in moves
                    ),
                    r["sample_id"],
                )
                records.append(as_original(moves, r["label"]))
            frame = calculate(cells, records, MOVEMENT_COLUMNS)
            frame.to_csv(stream, header=False, index=False, lineterminator="\n")
    result = pd.read_csv(csv_path, float_precision="round_trip")
    trace = pd.DataFrame(samples)
    require(
        result.columns.tolist() == MOVEMENT_COLUMNS and len(result) == len(trace),
        csv_path,
    )
    require(np.isfinite(result[MOVEMENT_COLUMNS[:-1]].to_numpy()).all(), csv_path)
    require(
        result["label"].equals(trace["label"])
        and result["movement_count"].equals(trace["moves"].astype(int)),
        manifest,
    )
    if variant == FULL:
        phase1 = trace["source_phase"] == "phase1"
        ids = trace.loc[phase1, "session_id"].str.removeprefix("phase1/")
        compare_values(result.loc[phase1], original.loc[ids])
    if variant == CLICK:
        require(set(trace["source_phase"]) == {"phase2"}, manifest)
        compare_values(result, pd.read_csv(repo / "datasets" / CLICK / f"{split}.csv"))
    return dict(
        rows=len(result),
        csv_sha256=digest(csv_path),
        segment_manifest=manifest.relative_to(repo).as_posix(),
        segment_manifest_sha256=digest(manifest),
        label_counts=trace["label"].value_counts().to_dict(),
        phase_counts=trace["source_phase"].value_counts().to_dict(),
        common_phase2_session_ids=common_ids,
        common_phase2_rows=int(trace["session_id"].isin(common_ids).sum()),
    )


def run(repo, reproduce=False):
    destination = repo / "datasets" / FOLDER
    if reproduce and not destination.is_dir():
        raise FileNotFoundError(destination)
    manifests = check_inputs(repo)
    original = verify_original(repo, repo / "raw_data", load_cells(repo))
    cells = load_cells(repo, MOVEMENT_CELLS)
    common = common_phase2(manifests)
    row_count = 0
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".export-") as tmp:
        staged = Path(tmp) / FOLDER
        for v in VARIANTS:
            folder = staged / v
            folder.mkdir(parents=True)
            splits = {
                s: export_split(
                    repo, folder, v, s, manifests[v, s], cells, original, common[s]
                )
                for s in SPLITS
            }
            row_count += sum(spec["rows"] for spec in splits.values())
            write_json(
                folder / "metadata.json",
                dict(
                    variant=v,
                    columns=MOVEMENT_COLUMNS,
                    target="label",
                    splits=splits,
                    notebook="01_data_exploration.ipynb",
                    cell_sha256={i: CELLS[i] for i in MOVEMENT_CELLS},
                    split_manifest="dataset_metadata/split_manifest.csv",
                    manifest_set_sha256=MANIFEST_SHA,
                    row_mapping="CSV data row i corresponds to segment manifest data row i (zero-based).",
                ),
            )
        if destination.exists():

            def signatures(root):
                return {
                    p.relative_to(root): digest(p)
                    for p in root.rglob("*")
                    if p.is_file()
                }

            require(
                signatures(staged) == signatures(destination),
                "Mevcut teslimatın dosyaları veya SHA-256 değerleri farklı",
            )
        else:
            staged.rename(destination)
    return {
        "csv_files": len(list(destination.glob("*/*.csv"))),
        "metadata_files": len(list(destination.glob("*/metadata.json"))),
        "rows": row_count,
        "common_phase2_sessions": {s: len(ids) for s, ids in common.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reproduce",
        action="store_true",
        help="Mevcut teslimatı baştan üretip karşılaştır",
    )
    print(json.dumps(run(REPO, parser.parse_args().reproduce), indent=2))
