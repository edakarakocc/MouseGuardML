"""Tests for verified source linkage and display-only result contracts."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import research
from results import read_results


class ResearchTests(unittest.TestCase):
    def test_published_feature_contract_and_summary(self):
        root = research.ROOT
        count = 0
        for variant in research.VARIANTS:
            for split in research.SPLITS:
                frame, digest = research.features(root, variant, split)
                self.assertEqual(tuple(frame.columns), (*research.FEATURES, "label"))
                self.assertEqual(len(digest), 64)
                count += len(frame)
        self.assertEqual(count, 51926)
        self.assertEqual(
            research.summary(root).query("variant == @research.FULL").sessions.sum(),
            265,
        )

    @unittest.skipUnless(
        (research.ROOT / "datasets/events").is_dir(), "Requires local archive"
    )
    def test_verified_link_and_window_clock(self):
        for phase in ("phase1", "phase2"):
            rows = research.compare_rows(research.ROOT, research.SHORT, "train", phase)
            sample = rows.iloc[0]
            view = research.trace_for(
                research.ROOT, sample, "test", variant=research.SHORT
            )
            self.assertEqual(len(view.points), sample.moves)
            self.assertTrue(all(0 <= t < 5000 for _, _, t in view.points))
            if phase == "phase1":
                self.assertFalse(view.clicks)
        with self.assertRaises(ValueError):
            research.events(research.ROOT, "../../.gitignore", "x")

    def test_legacy_model_paths_reach_about_with_pending_statuses(self):
        for page in ("models", "optimization"):
            with (
                self.subTest(page=page),
                patch.dict(
                    "os.environ",
                    {
                        "MOUSEGUARD_MODEL_RESULTS": "",
                        "MOUSEGUARD_OPTUNA_RESULTS": "",
                        "MOUSEGUARD_MODEL_ARTIFACT": "",
                        "MOUSEGUARD_MODEL_REPORT": "",
                    },
                ),
            ):
                app = AppTest.from_file(
                    Path(__file__).resolve().parents[1] / "app.py", default_timeout=15
                )
                app.query_params.update(page=page, lang="en", theme="light")
                app.run()
                self.assertFalse(app.exception)
                self.assertEqual(app.query_params["page"], "about")
                self.assertTrue(
                    any(
                        node.body.count("<small>Pending</small>") == 2
                        for node in app.get("html")
                    )
                )

    def test_external_report_contract_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            with patch.dict("os.environ", {"TEST_RESEARCH_REPORT": str(path)}):
                run = {
                    "dataset": research.FULL,
                    "algorithm": "SVM",
                    "split": "test",
                    "metrics": {"macro_f1": 0.5, "training_seconds": 0.25},
                }
                path.write_text(
                    json.dumps({"schema": 1, "runs": [run]}), encoding="utf-8"
                )
                self.assertEqual(read_results("TEST_RESEARCH_REPORT", "runs"), [run])
                run["metrics"]["accuracy"] = 1.1
                path.write_text(
                    json.dumps({"schema": 1, "runs": [run]}), encoding="utf-8"
                )
                with self.assertRaises(ValueError):
                    read_results("TEST_RESEARCH_REPORT", "runs")
                study = {
                    "dataset": research.SHORT,
                    "algorithm": "SVM",
                    "metric": "macro_f1",
                    "direction": "maximize",
                    "trials": [{"number": 0, "value": 0.5, "params": {"C": 2}}],
                }
                path.write_text(
                    json.dumps({"schema": 1, "studies": [study]}), encoding="utf-8"
                )
                self.assertEqual(
                    read_results("TEST_RESEARCH_REPORT", "studies"), [study]
                )

    def test_about_statuses_read_the_model_and_study_contracts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_path, study_path = root / "run.json", root / "study.json"
            run = {
                "dataset": research.FULL,
                "algorithm": "SVM",
                "split": "test",
                "metrics": {"macro_f1": 0.5, "training_seconds": 0.25},
                "confusion": {
                    "labels": list(research.CLASSES),
                    "counts": [[1, 1, 0], [0, 1, 1], [0, 1, 1]],
                },
            }
            study = {
                "dataset": research.FULL,
                "algorithm": "SVM",
                "metric": "macro_f1",
                "direction": "maximize",
                "trials": [
                    {"number": 0, "value": 0.4, "params": {"C": 1}},
                    {"number": 1, "value": 0.5, "params": {"C": 2}},
                ],
                "parameter_importance": {"C": 1},
                "before": {"macro_f1": 0.4},
                "after": {"macro_f1": 0.5},
            }
            run_path.write_text(
                json.dumps({"schema": 1, "runs": [run]}), encoding="utf-8"
            )
            study_path.write_text(
                json.dumps({"schema": 1, "studies": [study]}), encoding="utf-8"
            )
            with patch.dict(
                "os.environ",
                {
                    "MOUSEGUARD_MODEL_RESULTS": str(run_path),
                    "MOUSEGUARD_OPTUNA_RESULTS": str(study_path),
                    "MOUSEGUARD_MODEL_ARTIFACT": "",
                    "MOUSEGUARD_MODEL_REPORT": "",
                },
            ):
                app = AppTest.from_file(
                    Path(__file__).resolve().parents[1] / "app.py", default_timeout=15
                )
                app.query_params.update(page="about", lang="en", theme="light")
                app.run()
                self.assertFalse(app.exception)
                self.assertEqual(app.query_params["page"], "about")
                self.assertTrue(
                    any(
                        node.body.count("<small>Ready</small>") == 4
                        for node in app.get("html")
                    )
                )
