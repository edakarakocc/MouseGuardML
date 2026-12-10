"""Select the full local archive or a compact copy of its published CSV rows."""

from dataclasses import dataclass, replace
from pathlib import Path

import pandas as pd

import research as data
from traces import Trace
from trajectory_package import configured_package, package_records


@dataclass(frozen=True)
class TrajectoryGroup:
    base: Path
    variant: str
    rows: pd.DataFrame
    features: pd.DataFrame
    packaged: dict[int, Trace] | None = None

    def trace(self, index, title):
        if self.packaged is not None:
            return replace(self.packaged[index], title=title)
        return data.trace_for(
            self.base, self.rows.loc[index], title, variant=self.variant
        )


def open_group(base, variant, split, *, prefer_package=False):
    payload = configured_package() if prefer_package else None
    if payload is None and (base / "datasets/events").is_dir():
        rows = data.linked(base, variant, split)
        if rows is not None and not rows.empty:
            return TrajectoryGroup(
                base, variant, rows, data.features(base, variant, split)[0]
            )
    if payload is None and not prefer_package:
        payload = configured_package()
    if payload is None:
        return None

    features, csv_sha = data.features(data.ROOT, variant, split)
    traces = package_records(payload, f"{variant}/{split}.json", csv_sha)
    for index, trace in traces.items():
        if (
            index not in features.index
            or trace.label != features.at[index, "label"]
            or len(trace.points) != features.at[index, "movement_count"]
        ):
            raise ValueError("Trajectory package row does not match the experiment CSV")
    rows = features.loc[list(traces), ["label"]]
    return TrajectoryGroup(data.ROOT, variant, rows, features, traces)
