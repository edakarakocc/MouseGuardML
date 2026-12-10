"""Üretilmiş gerçek arşiv üzerinde teslimat regresyonları."""

import json
import unittest
from collections import Counter

from pool import assign_split
from prepare import REPO
from reference import load_cells, verify_original
from segments import CLICK, FULL, VARIANTS
from validate import read_csv, validate


class PreparedDatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = REPO / "dataset_metadata"
        cls.data = REPO / "datasets"
        cls.raw = REPO / "raw_data"
        cls.inventory = read_csv(cls.meta / "session_manifest.csv")
        cls.accepted = [r for r in cls.inventory if r["status"] == "accepted"]

    def test_reference_equivalence(self):
        verify_original(REPO, self.raw, load_cells(REPO))

    def test_split_replay(self):
        actual = {
            r["session_id"]: (r["group_id"], r["split"])
            for r in read_csv(self.meta / "split_manifest.csv")
        }
        self.assertEqual(assign_split(self.accepted), actual)

    def test_archive_census(self):
        report = json.loads((self.meta / "data_quality_report.json").read_bytes())
        for p, expected in (("phase1", 211), ("phase2", 53)):
            self.assertEqual(report["archive"][p]["files"], expected)
        self.assertEqual(len(self.accepted), 265)
        self.assertEqual(
            len({r["session_id"] for r in self.inventory}), len(self.inventory)
        )
        self.assertTrue(
            all(r["source_records"] and r["annotations"] for r in self.accepted)
        )

    def test_clock_and_click_coverage(self):
        self.assertTrue(all(not r["participant_id"] for r in self.inventory))
        meta = json.loads((self.data / FULL / "metadata.json").read_bytes())
        self.assertEqual(meta["unreliable_click_counts"], 1)
        click_samples = read_csv(self.data / CLICK / "train_segments.csv")
        self.assertEqual({r["source_phase"] for r in click_samples}, {"phase2"})
        rejections = read_csv(self.meta / "rejected_segments.csv")
        missing_clocks = Counter(
            r["source_phase"] for r in rejections if r["reason"] == "no_click_clock"
        )
        self.assertEqual(missing_clocks, {"phase1": 2036})

    def test_all_variants_and_groups(self):
        totals = validate(self.data, self.meta, self.raw)
        self.assertEqual(totals["group_intersections"], 0)
        summary = read_csv(self.meta / "dataset_summary.csv")
        self.assertEqual(len(summary), len(VARIANTS) * 3)
        self.assertEqual(
            sum(int(r["samples"]) for r in summary), totals["segment_rows"]
        )
        for row in summary:
            n = int(row["samples"])
            self.assertEqual(
                sum(int(row[k]) for k in ("human", "moderate_bot", "advanced_bot")), n
            )
            self.assertEqual(int(row["phase1"]) + int(row["phase2"]), n)
