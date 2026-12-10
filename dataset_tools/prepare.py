"""MouseGuard yerel veri hazırlama giriş noktası (Python 3.11+, pandas)."""

import argparse
import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from audit import audit_sources
from inventory import file_inventory
from pool import EVENT_FIELDS, SESSION_FIELDS, assign_split, build_pool
from reference import COLUMNS, load_cells, verify_original
from segments import segment
from source import LABELS, digest, extract, rows, write_json
from validate import validate

REPO = Path(__file__).resolve().parents[1]


def build(archive, raw, temp):
    data, meta = temp / "datasets", temp / "dataset_metadata"
    cells = load_cells(REPO)
    verify_original(REPO, raw, cells)
    inventory, stats = build_pool(raw, data)
    accepted = [r for r in inventory if r["status"] == "accepted"]
    assignment = assign_split(accepted)
    groups = [
        dict(
            session_id=r["session_id"],
            source_phase=r["source_phase"],
            label=r["label"],
            participant_id="",
            group_id=assignment[r["session_id"]][0],
            split=assignment[r["session_id"]][1],
        )
        for r in accepted
    ]
    rows(meta / "session_manifest.csv", SESSION_FIELDS, inventory)
    rows(meta / "split_manifest.csv", groups[0].keys(), groups)
    summaries, rejected, effects = segment(data, accepted, assignment, cells)
    rows(meta / "dataset_summary.csv", summaries[0].keys(), summaries)
    rows(meta / "rejected_segments.csv", rejected[0].keys(), rejected)
    write_json(
        meta / "feature_schema.json",
        dict(
            columns=COLUMNS,
            labels=LABELS,
            target="label",
            events=EVENT_FIELDS,
            units=[
                "class",
                "count",
                "ms",
                "coordinate_unit",
                "coordinate_unit/ms",
                "coordinate_unit/ms",
                "coordinate_unit/ms",
                "ratio",
                "coordinate_unit/ms",
                "count",
                "count",
            ],
        ),
    )
    states = Counter((r["source_phase"], r["status"]) for r in inventory)
    quality = dict(
        archive_sha256=digest(archive),
        archive=stats,
        seed=42,
        requested_ratios=[0.70, 0.15, 0.15],
        known_participants=0,
        reference_equivalence="prepared_data/train.csv + test.csv, rtol=atol=1e-12",
        status={
            p: {k: v for (phase, k), v in states.items() if phase == p} for p in stats
        },
        cross_phase_base_overlap=len(
            set(r["base_id"] for r in inventory if r["source_phase"] == "phase1")
            & set(r["base_id"] for r in inventory if r["source_phase"] == "phase2")
        ),
        cross_phase_accepted_trajectory_overlap=len(
            {r["trajectory_sha256"] for r in accepted if r["source_phase"] == "phase1"}
            & {
                r["trajectory_sha256"]
                for r in accepted
                if r["source_phase"] == "phase2"
            }
        ),
        rejections=effects,
        checks=validate(data, meta, raw),
    )
    write_json(meta / "data_quality_report.json", quality)
    evidence = audit_sources(raw, data, meta)
    rows(meta / "raw_record_audit.csv", evidence[0].keys(), evidence)
    return quality


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument(
        "--verify-only", action="store_true", help="Kayıtlı sonuçları doğrula"
    )
    parser.add_argument(
        "--reproduce",
        action="store_true",
        help="Yeniden üret ve her dosyanın SHA-256 özetini karşılaştır",
    )
    args = parser.parse_args()
    raw = REPO / "raw_data"
    if args.verify_only:
        file_inventory(REPO, args.archive, compare=True)
        print(validate(REPO / "datasets", REPO / "dataset_metadata", raw))
        return
    extract(args.archive, raw)
    with tempfile.TemporaryDirectory(dir=REPO / "datasets", prefix=".build-") as stage:
        temp = Path(stage)
        report = build(args.archive, raw, temp)
        products = sorted(p for p in temp.rglob("*") if p.is_file())
        missing = []
        for path in products:
            dest = REPO / path.relative_to(temp)
            if dest.exists():
                if digest(path) != digest(dest):
                    raise ValueError(f"Mevcut çıktı farklı, üzerine yazılmadı: {dest}")
            elif args.reproduce:
                raise ValueError(f"Karşılaştırılacak dosya eksik: {dest}")
            else:
                missing.append((path, dest))
        for path, dest in missing:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with path.open("rb") as src, dest.open("xb") as target:
                shutil.copyfileobj(src, target)
        inventory_size = file_inventory(REPO, args.archive, compare=args.reproduce)
        print(
            json.dumps(
                dict(
                    outputs=len(products),
                    inventory_paths=inventory_size,
                    new=len(missing),
                    checks=report["checks"],
                ),
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
