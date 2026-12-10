import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from inference import (
    FEATURES,
    InsufficientMovement,
    ModelUnavailable,
    capture_features,
    load_model,
    trusted_model,
)


class InferenceTests(unittest.TestCase):
    def test_original_feature_cells_and_half_open_window(self):
        points = [(t, 0, t) for t in range(19)] + [(19, 0, 14999)]
        features = capture_features(points).iloc[0]
        self.assertEqual(tuple(features.index), FEATURES)
        self.assertEqual(features["movement_count"], 20)
        self.assertEqual(features["total_time"], 14999)
        self.assertEqual(features["total_distance"], 19)
        self.assertEqual(features["straightness"], 1)
        with self.assertRaisesRegex(ValueError, "outside"):
            capture_features([*points, (20, 0, 15000)])

    def test_rejects_short_and_low_timestamp_windows(self):
        for points in (
            [(0, 0, t) for t in range(19)],
            [(0, 0, t // 10) for t in range(20)],
        ):
            with self.subTest(points=points), self.assertRaises(InsufficientMovement):
                capture_features(points)

    def test_untrusted_bytes_are_rejected_before_loading(self):
        with self.assertRaisesRegex(ModelUnavailable, "SHA-256"):
            trusted_model(b"unknown model")

    def test_missing_model_is_reported(self):
        with (
            TemporaryDirectory() as directory,
            patch("inference.MODEL_PATH", Path(directory) / "missing.pkl"),
            self.assertRaisesRegex(ModelUnavailable, "unavailable"),
        ):
            load_model()
