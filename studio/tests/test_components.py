import json
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from components import canvas, json_value


class ComponentTests(unittest.TestCase):
    def test_nested_numeric_payload(self):
        selected = pd.Index([4, 7], dtype="int64")[0]
        speed = np.float64(0.12345678901234566)
        payload = {
            "traces": (
                {
                    "selected": selected,
                    "options": [np.uint64(4), np.int32(7)],
                    "points": np.array([[1, 2, 3]], dtype=np.int16),
                },
            ),
            "extra": pd.Series([np.float32(0.1), np.float32(1.25)], dtype="float32"),
            "speed": np.array(speed),
            "dark": np.bool_(True),
        }
        result = json_value(payload)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(
            result["traces"][0],
            {"selected": 4, "options": [4, 7], "points": [[1, 2, 3]]},
        )
        self.assertEqual(result["extra"], [float(np.float32(0.1)), 1.25])
        self.assertEqual(result["speed"], float(speed))
        self.assertIs(result["dark"], True)
        self.assertIsInstance(payload["traces"][0]["selected"], np.int64)

    def test_unsafe_numbers_and_non_json_scalars_are_rejected(self):
        for value in (2**53, np.uint64(2**53), np.float32("inf"), float("nan")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                json_value({"values": [value]})
        for value in (
            pd.NA,
            pd.Timestamp("2026-12-01"),
            np.timedelta64(1, "ns"),
            1j,
            {1: True},
        ):
            with self.subTest(value=value), self.assertRaises(TypeError):
                json_value(value)

    def test_canvas_keeps_the_widget_callback_outside_the_payload(self):
        def changed():
            pass

        with patch("components._canvas") as component:
            canvas(key="trace", on_change=changed, traces=[{"selected": np.int64(4)}])
        component.assert_called_once_with(
            key="trace", on_change=changed, traces=[{"selected": 4}]
        )
        self.assertIs(type(component.call_args.kwargs["traces"][0]["selected"]), int)

    def test_unexpected_page_error_has_localized_message_and_logs_exception(self):
        app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py")
        app.query_params["page"] = "models"
        app.query_params["lang"] = "en"
        with (
            patch("results.json.loads", side_effect=RuntimeError("private example")),
            patch.dict("os.environ", {"MOUSEGUARD_MODEL_RESULTS": __file__}),
            self.assertLogs("mouseguard.studio", level="ERROR") as logs,
        ):
            app.run()
        self.assertFalse(app.exception)
        self.assertEqual(
            app.error[0].value, "This page could not load. Refresh and try again."
        )
        self.assertIn("RuntimeError: private example", "\n".join(logs.output))
