"""Build the deterministic, local review package from the verified full archive."""

import argparse
import json
from io import BytesIO
from pathlib import Path
from random import Random
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pandas as pd

import research as data
from inference import feature_cells
from trajectory_package import (
    ADAPTATION,
    ATTRIBUTION,
    DEFAULT_PATH,
    LICENSE,
    MAX_ARCHIVE_BYTES,
    PAPER,
    PER_CLASS,
    SCHEMA,
    SEED,
    SOURCE,
    digest,
    package_records,
)


def json_bytes(value):
    return json.dumps(
        value, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode()


def sampled_indices(rows, variant, split):
    indices = []
    for label in data.CLASSES:
        candidates = rows.index[rows.label.eq(label)].tolist()
        if len(candidates) < PER_CLASS:
            raise ValueError(f"Too few {label} trajectories in {variant}/{split}")
        rng = Random(f"{SEED}:{variant}:{split}:{label}")
        indices.extend(rng.sample(candidates, PER_CLASS))
    return sorted(indices)


def verify_features(traces, recorded):
    inputs = [
        {
            "label": trace.label,
            "mousemove_times": ",".join(str(t) for _, _, t in trace.points),
            "mousemove_total_behaviour": "".join(
                f"[{x},{y}]" for x, y, _ in trace.points
            ),
            "total_behaviour": "",
        }
        for trace in traces
    ]
    calculate, cells = feature_cells()
    columns = [*data.FEATURES, "label"]
    actual = calculate(cells, inputs, columns=columns)
    pd.testing.assert_frame_equal(
        actual,
        recorded[columns].reset_index(drop=True),
        check_dtype=False,
        rtol=1e-12,
        atol=1e-12,
    )


def build_package(base):
    groups, members = {}, {}
    for variant in data.VARIANTS:
        for split in data.SPLITS:
            rows = data.linked(base, variant, split)
            if rows is None or rows.empty:
                raise ValueError(
                    f"Missing verified segment manifest for {variant}/{split}"
                )
            features, csv_sha = data.features(data.ROOT, variant, split)
            if csv_sha != data.features(base, variant, split)[1]:
                raise ValueError(
                    f"Archive CSV differs from the checked-in {variant}/{split} CSV"
                )
            indices = sampled_indices(rows, variant, split)
            traces = [
                data.trace_for(base, rows.loc[index], "", variant=variant)
                for index in indices
            ]
            verify_features(traces, features.loc[indices])
            name = f"{variant}/{split}.json"
            records = [
                {
                    "row": int(index),
                    "label": trace.label,
                    "window_ms": trace.window_ms,
                    "points": trace.points,
                    "clicks": trace.clicks,
                }
                for index, trace in zip(indices, traces, strict=True)
            ]
            members[name] = json_bytes(records)
            groups[name] = {"csv_sha256": csv_sha, "sha256": digest(members[name])}
    meta = dict(
        schema=SCHEMA,
        seed=SEED,
        per_class=PER_CLASS,
        source=SOURCE,
        license=LICENSE,
        paper=PAPER,
        attribution=ATTRIBUTION,
        adaptation=ADAPTATION,
        groups=groups,
    )
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        for name, body in [("manifest.json", json_bytes(meta)), *members.items()]:
            archive.writestr(
                ZipInfo(name), body, compress_type=ZIP_DEFLATED, compresslevel=6
            )
    payload = stream.getvalue()
    if len(payload) > MAX_ARCHIVE_BYTES:
        raise ValueError("Trajectory package exceeds the byte limit")
    for name, info in groups.items():
        package_records(payload, name, info["csv_sha256"])
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=data.root())
    parser.add_argument("--output", type=Path, default=DEFAULT_PATH)
    options = parser.parse_args()
    payload = build_package(options.archive.resolve())
    options.output.parent.mkdir(parents=True, exist_ok=True)
    with options.output.open("xb") as output:
        output.write(payload)
    print(
        f"{len(data.VARIANTS) * len(data.SPLITS) * len(data.CLASSES) * PER_CLASS} trajectories, {len(payload)} bytes, SHA-256 {digest(payload)}"
    )
