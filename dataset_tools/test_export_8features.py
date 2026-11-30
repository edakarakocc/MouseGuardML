"""Yerel sekiz özellikli teslimatı ayrı bir okuma yolundan sınar."""

import hashlib
import json
import unittest

import numpy as np
import pandas as pd

from export_8features import FOLDER, REPO
from pool import SPLITS, read_events
from reference import MOVEMENT_COLUMNS, as_original, calculate, load_cells
from segments import VARIANTS
from source import digest


class EightFeatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = REPO / "datasets" / FOLDER
        cls.cells = load_cells(REPO)

    def test_published_splits_and_reference_samples(self):
        total = 0
        for variant in VARIANTS:
            folder = self.root / variant
            meta = json.loads((folder / "metadata.json").read_bytes())
            self.assertEqual(
                {p.name for p in folder.iterdir()},
                {"train.csv", "validation.csv", "test.csv", "metadata.json"},
            )
            for split in SPLITS:
                with self.subTest(variant=variant, split=split):
                    spec = meta["splits"][split]
                    path = folder / f"{split}.csv"
                    self.assertEqual(digest(path), spec["csv_sha256"])
                    manifest = REPO / spec["segment_manifest"]
                    self.assertEqual(digest(manifest), spec["segment_manifest_sha256"])
                    trace = pd.read_csv(manifest)
                    features = pd.read_csv(path)
                    self.assertEqual(list(features), MOVEMENT_COLUMNS)
                    self.assertEqual(len(features), spec["rows"])
                    np.testing.assert_array_equal(features.label, trace.label)
                    np.testing.assert_array_equal(features.movement_count, trace.moves)
                    self.assertTrue(
                        np.isfinite(features.drop(columns="label")).all().all()
                    )
                    # Re-read a deterministic segment from each CSV using all three
                    # original cells and compare the movement-column projection.
                    index = int.from_bytes(
                        hashlib.sha256(f"{variant}/{split}".encode()).digest()
                    ) % len(trace)
                    r = trace.iloc[index]
                    events = read_events(REPO / "datasets" / r.events_file)
                    moves = [
                        e for e in events[r.first_row : r.stop_row] if e.kind == "move"
                    ]
                    ref = calculate(self.cells, [as_original(moves, r.label)])
                    pd.testing.assert_frame_equal(
                        features.iloc[[index]].reset_index(drop=True),
                        ref[MOVEMENT_COLUMNS],
                        rtol=1e-12,
                        atol=1e-12,
                    )
                    total += len(features)
        self.assertEqual(total, 51926)

    def test_common_phase2_cohort(self):
        seen = set()
        for split in SPLITS:
            traces = {
                v: pd.read_csv(REPO / "datasets" / v / f"{split}_segments.csv")
                for v in VARIANTS
            }
            cohort = set.intersection(
                *(
                    set(t.loc[t.source_phase == "phase2", "session_id"])
                    for t in traces.values()
                )
            )
            self.assertTrue(cohort)
            self.assertTrue(cohort.isdisjoint(seen))
            seen.update(cohort)
            for v, trace in traces.items():
                meta = json.loads((self.root / v / "metadata.json").read_bytes())[
                    "splits"
                ][split]
                self.assertEqual(meta["common_phase2_session_ids"], sorted(cohort))
                self.assertEqual(
                    meta["common_phase2_rows"], trace.session_id.isin(cohort).sum()
                )
