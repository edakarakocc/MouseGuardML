import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from archive import GROUPS, map_sessions, parse_trace, raw_path
from data import FEATURES, read_features, search_features
from model import read_artifact_metadata, read_report
from traces import read_browser_recording


def raw_document(session):
    return {
        "session_id": session,
        "total_behaviour": "[m(0,0)][c(l)][m(3,4)][s(3)][m(6,4)][c(r)]",
        "mousemove_times": "100,110,125,",
        "mousemove_total_behaviour": "[0,0][3,4][6,4]",
    }


class DataTests(unittest.TestCase):
    def test_checked_in_schema_and_search(self):
        frame = read_features().assign(session="")
        self.assertEqual(
            frame["split"].value_counts().to_dict(), {"Train": 105, "Test": 45}
        )
        self.assertEqual(len(FEATURES), 10)
        self.assertEqual(len(search_features(frame, "Test Human")), 15)

    def test_verified_mapping_requires_positional_and_unique_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for group in GROUPS:
                folder = root / "annotations" / group
                folder.mkdir(parents=True)
                for split in ("train", "test"):
                    (folder / split).write_text("", encoding="utf-8")
            annotation = root / "annotations" / GROUPS[0] / "train"
            for session in ("one", "two"):
                path = raw_path(root, GROUPS[0], session)
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps(raw_document(session)), encoding="utf-8")
            one = dict(
                split="Train",
                row=1,
                label="human",
                movement_count=3,
                total_time=25,
                left_click_counts=1,
                right_click_counts=1,
            )
            annotation.write_text("one human\n", encoding="utf-8")
            frame = pd.DataFrame([one])
            self.assertEqual(
                map_sessions(root, frame), {("Train", 1): ("one", GROUPS[0])}
            )
            self.assertEqual(map_sessions(root, frame.assign(total_time=24)), {})
            annotation.write_text("one human\ntwo human\n", encoding="utf-8")
            self.assertEqual(
                map_sessions(root, pd.DataFrame([one, dict(one, row=2)])), {}
            )
            with self.assertRaises(ValueError):
                raw_path(root, GROUPS[0], "../out")


class TraceTests(unittest.TestCase):
    def test_source_clicks_anchor_to_previous_movement(self):
        trace, stamps, backsteps = parse_trace(raw_document("one"), "Human")
        self.assertEqual(stamps, (100, 110, 125))
        self.assertEqual(backsteps, 0)
        self.assertEqual(trace.points, ((0, 0, 0), (3, 4, 10), (6, 4, 25)))
        self.assertEqual(trace.clicks, ((0, 0, 0, "left"), (6, 4, 25, "right")))
        self.assertIsNone(trace.ticks_per_second)

    def test_does_not_fake_clicks_from_misaligned_stream(self):
        raw = dict(raw_document("one"), total_behaviour="[m(5,0)][c(l)]")
        trace, _, _ = parse_trace(raw, "Human")
        self.assertEqual(trace.clicks, ())
        self.assertEqual(trace.click_counts, (1, 0))

    def test_backstep_preserves_original_and_positive_intervals(self):
        raw = dict(raw_document("one"), mousemove_times="100,90,110,")
        trace, stamps, backsteps = parse_trace(raw, "Human")
        self.assertEqual(stamps, (100, 90, 110))
        self.assertEqual(backsteps, 1)
        self.assertEqual([point[2] for point in trace.points], [0, 0, 20])

    def test_browser_validation_and_click_only(self):
        for events in (
            [[0, 0, 2], [1, 1, 1]],
            [[1, 2]],
            [[float("inf"), 0, 1]],
            [[True, 0, 1]],
        ):
            with self.subTest(events=events), self.assertRaises(ValueError):
                read_browser_recording(dict(schema=1, points=events, clicks=[]), "live")
        with self.assertRaises(ValueError):
            read_browser_recording(dict(schema=1, points=[], clicks=[]), "live")
        trace = read_browser_recording(
            dict(schema=1, points=[], clicks=[[1, 2, 0, "left"]]), "lab"
        )
        self.assertEqual(trace.source, "lab")
        self.assertEqual(trace.ticks_per_second, 1000)


class ModelTests(unittest.TestCase):
    def test_model_is_optional_and_metadata_does_not_load_code(self):
        with patch.dict(
            "os.environ",
            {"MOUSEGUARD_MODEL_REPORT": "", "MOUSEGUARD_MODEL_ARTIFACT": ""},
        ):
            self.assertIsNone(read_report())
            self.assertIsNone(read_artifact_metadata())
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "artifact"
            file.write_bytes(b"test")
            with patch.dict("os.environ", {"MOUSEGUARD_MODEL_ARTIFACT": str(file)}):
                self.assertEqual(
                    read_artifact_metadata(),
                    (
                        "artifact",
                        4,
                        "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
                    ),
                )

    def test_report_validates_scoring_and_matrix(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evaluation.json"
            with patch.dict("os.environ", {"MOUSEGUARD_MODEL_REPORT": str(path)}):
                report = dict(
                    schema=1,
                    model="Validation test",
                    version="1",
                    split="Test",
                    metrics={"macro_f1": 0.75},
                    confusion={
                        "labels": ["human", "moderate_bot", "advanced_bot"],
                        "counts": [[1, 0, 0], [1, 1, 0], [0, 1, 1]],
                    },
                )
                path.write_text(json.dumps(report), encoding="utf-8")
                self.assertEqual(read_report(), report)
                report["confusion"]["counts"][0] = [1]
                path.write_text(json.dumps(report), encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_report()


class AppSmokeTests(unittest.TestCase):
    def test_features_only_startup_without_phase1(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(
                "os.environ",
                {
                    "MOUSEGUARD_DATA_DIR": directory,
                    "MOUSEGUARD_RESEARCH_DIR": directory,
                },
            ),
            patch("trajectory_source.configured_package", return_value=None),
        ):
            app = AppTest.from_file(
                Path(__file__).resolve().parents[1] / "app.py", default_timeout=15
            )
            app.query_params["page"] = "overview"
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(
                any("Olay dosyaları" in node.body for node in app.get("html"))
            )
            self.assertEqual(app.query_params["page"], "trajectories")
            app.query_params["page"] = "trajectories"
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(
                any("Olay dosyaları" in node.body for node in app.get("html"))
            )

    def test_default_route_is_the_bilingual_landing_page(self):
        for lang, title in (
            ("tr", "Her hareketin bir karakteri vardır."),
            ("en", "Every movement has a character."),
        ):
            with self.subTest(lang=lang):
                app = AppTest.from_file(
                    Path(__file__).resolve().parents[1] / "app.py", default_timeout=15
                )
                app.query_params["lang"] = lang
                app.run()
                self.assertFalse(app.exception)
                self.assertFalse(app.radio)
                self.assertTrue(any(title in node.body for node in app.get("html")))
