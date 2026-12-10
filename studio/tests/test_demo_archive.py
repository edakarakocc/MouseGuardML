"""Regression coverage for held-out records in the live demo."""

import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import research as data
from demo_archive import BOT_LABELS, select_index, verify_case
from demo_ui import ARCHIVE, PREVIOUS, RESULT, SLOT, handle_event
from inference import predict
from trajectory_source import open_group


class ArchiveSelectionTests(unittest.TestCase):
    def test_selection_uses_only_the_requested_class_and_avoids_repeats(self):
        rows = pd.DataFrame(
            {"label": ["human", "moderate_bot", "moderate_bot", "advanced_bot"]}
        )
        self.assertEqual(select_index(rows, "moderate_bot", previous=1), 2)
        self.assertEqual(select_index(rows, "advanced_bot", previous=3), 3)
        with self.assertRaises(ValueError):
            select_index(rows, "human", previous=None)

    def test_unconfigured_archive_requires_the_local_events(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch("trajectory_source.configured_package", return_value=None),
        ):
            self.assertIsNone(open_group(Path(directory), data.MODEL_VARIANT, "test"))


@unittest.skipUnless(
    (data.root() / "datasets/events").is_dir(), "Requires local archive"
)
class ArchiveInferenceTests(unittest.TestCase):
    def setUp(self):
        self.base = data.root()
        self.group = open_group(self.base, data.MODEL_VARIANT, "test")
        self.assertIsNotNone(self.group)
        self.rows = self.group.rows

    def test_all_bot_windows_match_the_held_out_csv_and_keep_errors(self):
        rows = self.rows[self.rows.label.isin(BOT_LABELS)]
        self.assertEqual(Counter(rows.label), {"moderate_bot": 95, "advanced_bot": 276})
        mismatches = []
        for row in rows.itertuples():
            points, values = verify_case(self.group, row.Index)
            self.assertEqual(len(points), row.moves)
            decision, probabilities = predict(values)
            self.assertAlmostEqual(sum(probabilities.values()), 1.0)
            if decision != row.label:
                mismatches.append((row.Index, row.label, decision))
        self.assertEqual(
            mismatches, [(203, "moderate_bot", "human"), (309, "moderate_bot", "human")]
        )

    def test_result_uses_server_features_and_preserves_a_wrong_prediction(self):
        token = "a" * 32
        state = {
            SLOT: {"action": "start_archive", "mode": "moderate_bot", "request": token}
        }
        with patch("demo_archive.choice", return_value=203) as choose:
            handle_event(state, self.group)
        self.assertIn(203, choose.call_args.args[0])
        self.assertEqual(state[PREVIOUS]["moderate_bot"], 203)
        self.assertNotIn(RESULT, state)

        state[SLOT] = {"action": "finish_archive", "request": "b" * 32}
        handle_event(state, self.group)
        self.assertIn(ARCHIVE, state)
        self.assertNotIn(RESULT, state)

        state[SLOT] = {
            "action": "finish_archive",
            "request": token,
            "points": [],
            "mode": "advanced_bot",
        }
        handle_event(state, self.group)
        self.assertNotIn(ARCHIVE, state)
        status, prediction, probabilities, features, actual = state[RESULT]
        self.assertEqual(
            (status, prediction, actual), ("result", "human", "moderate_bot")
        )
        self.assertEqual((prediction, probabilities), predict(features))
