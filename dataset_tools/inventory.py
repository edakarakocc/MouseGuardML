"""Arşiv üyeleri ve türetilmiş deney dosyaları için tam yerel yol/SHA envanteri."""

import csv
import io
import json
import zipfile

from pool import SPLITS
from segments import VARIANTS
from source import digest


def file_inventory(repo, archive, *, compare=False):
    with zipfile.ZipFile(archive) as z:
        paths = {repo / "raw_data" / i.filename for i in z.infolist() if not i.is_dir()}
    meta = repo / "dataset_metadata"
    for name in (
        "session_manifest.csv",
        "split_manifest.csv",
        "dataset_summary.csv",
        "data_quality_report.json",
        "feature_schema.json",
        "rejected_segments.csv",
        "raw_record_audit.csv",
    ):
        paths.add(meta / name)
    with (meta / "session_manifest.csv").open(encoding="utf-8") as stream:
        for s in csv.DictReader(stream):
            if s["events_file"]:
                paths.add(repo / "datasets" / s["events_file"])
    for v in VARIANTS:
        folder = repo / "datasets" / v
        info = folder / "metadata.json"
        paths.add(info)
        has_features = json.loads(info.read_bytes())["feature_csv"]
        for split in SPLITS:
            paths.add(folder / f"{split}_segments.csv")
            if has_features:
                paths.add(folder / f"{split}.csv")
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["path", "bytes", "sha256"])
    for path in sorted(paths, key=lambda p: p.as_posix()):
        writer.writerow(
            [path.relative_to(repo).as_posix(), path.stat().st_size, digest(path)]
        )
    data = buffer.getvalue().encode()
    dest = meta / "file_inventory.csv"
    if dest.exists() or compare:
        if dest.read_bytes() != data:
            raise ValueError("Yerel dosya envanteri değişti.")
    else:
        with dest.open("xb") as stream:
            stream.write(data)
    return len(paths)
