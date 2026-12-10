"""Checks for the sampled package, its integrity boundary and demo selection."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import research as data
from build_trajectory_package import sampled_indices, verify_features
from demo_archive import BOT_LABELS, verify_case
from demo_ui import ARCHIVE, RESULT, SLOT, handle_event
from inference import predict
from trajectory_package import (
    DEFAULT_PATH,
    configured_package,
    digest,
    package_manifest,
    package_records,
    remote_bytes,
)
from trajectory_source import open_group


class PackageBoundaryTests(unittest.TestCase):
    def test_default_package_is_detected_and_pinned_without_environment(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(os.environ, {}, clear=True),
        ):
            path = Path(directory) / "mouseguard-sample.zip"
            approved = b"reviewed bytes"
            with (
                patch("trajectory_package.DEFAULT_PATH", path),
                patch("trajectory_package.BUNDLED_SHA256", digest(approved)),
            ):
                self.assertIsNone(configured_package())
                path.write_bytes(approved)
                self.assertEqual(configured_package(), approved)
                path.write_bytes(b"modified bytes with a different length")
                with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    configured_package()

    def test_bad_zip_and_untrusted_url_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "package ZIP"):
            package_manifest(b"not a ZIP file")
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            remote_bytes("http://example.invalid/package.zip", "0" * 64)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            remote_bytes("https://example.invalid/package.zip", "")

    def test_server_checks_remote_bytes_against_the_pin(self):
        class Response(io.BytesIO):
            def geturl(self):
                return "https://example.invalid/package.zip"

        with patch("trajectory_package.build_opener") as build:
            build.return_value.open.return_value = Response(b"different bytes")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                remote_bytes("https://example.invalid/package.zip", "0" * 64)


@unittest.skipUnless(
    os.getenv("MOUSEGUARD_TRAJECTORY_PACKAGE") or DEFAULT_PATH.is_file(),
    "Requires the local review package",
)
class PackageIntegrationTests(unittest.TestCase):
    def test_all_groups_reproduce_csv_features_and_match_original_archive(self):
        has_archive = (data.root() / "datasets/events").is_dir()
        with tempfile.TemporaryDirectory() as directory:
            for variant in data.VARIANTS:
                for split in data.SPLITS:
                    with self.subTest(variant=variant, split=split):
                        group = open_group(Path(directory), variant, split)
                        self.assertIsNotNone(group)
                        self.assertEqual(
                            group.rows.label.value_counts().to_dict(),
                            dict.fromkeys(data.CLASSES, 5),
                        )
                        verify_features(
                            list(group.packaged.values()),
                            group.features.loc[group.rows.index],
                        )
                        if has_archive:
                            rows = data.linked(data.root(), variant, split)
                            self.assertEqual(
                                group.rows.index.tolist(),
                                sampled_indices(rows, variant, split),
                            )
                            for index, actual in group.packaged.items():
                                self.assertEqual(
                                    actual,
                                    data.trace_for(
                                        data.root(),
                                        rows.loc[index],
                                        "",
                                        variant=variant,
                                    ),
                                )

    def test_bot_demo_uses_package_rows_and_isolates_pending_state(self):
        group = open_group(data.root(), data.MODEL_VARIANT, "test", prefer_package=True)
        self.assertIsNotNone(group.packaged)
        for label in BOT_LABELS:
            self.assertEqual(int(group.rows.label.eq(label).sum()), 5)
            for index in group.rows.index[group.rows.label.eq(label)]:
                points, features = verify_case(group, index)
                self.assertEqual(points, group.packaged[index].points)
                expected = predict(group.features.loc[index].to_dict())
                state = {
                    SLOT: {
                        "action": "start_archive",
                        "request": "f" * 32,
                        "mode": label,
                    }
                }
                with patch("demo_archive.choice", return_value=index) as pick:
                    handle_event(state, group)
                self.assertIn(index, pick.call_args.args[0])
                self.assertEqual(state[ARCHIVE][2], points)
                state[SLOT] = {"action": "finish_archive", "request": "f" * 32}
                handle_event(state, group)
                self.assertEqual(state[RESULT], ("result", *expected, features, label))
        token_a, token_b = "a" * 32, "b" * 32
        first = {
            SLOT: {"action": "start_archive", "request": token_a, "mode": BOT_LABELS[0]}
        }
        second = {
            SLOT: {"action": "start_archive", "request": token_b, "mode": BOT_LABELS[1]}
        }
        handle_event(first, group)
        handle_event(second, group)
        first[SLOT] = {"action": "finish_archive", "request": token_b}
        handle_event(first, group)
        self.assertNotIn(RESULT, first)
        first[SLOT] = {"action": "finish_archive", "request": token_a}
        handle_event(first, group)
        self.assertEqual(first[RESULT][-1], BOT_LABELS[0])
        self.assertEqual(second[ARCHIVE][:2], (token_b, BOT_LABELS[1]))
        self.assertNotIn(RESULT, second)

    def test_modified_group_and_invalid_csv_link_are_rejected(self):
        payload = configured_package()
        name = f"{data.MODEL_VARIANT}/test.json"
        _, csv_sha = data.features(data.ROOT, data.MODEL_VARIANT, "test")
        with self.assertRaisesRegex(ValueError, "experiment CSV"):
            package_records(payload, name, "0" * 64)
        stream = io.BytesIO()
        with ZipFile(io.BytesIO(payload)) as original, ZipFile(stream, "w") as modified:
            for key in original.namelist():
                body = original.read(key)
                if key == name:
                    rows = json.loads(body)
                    rows[0]["points"][0][0] += 1
                    body = json.dumps(rows).encode()
                modified.writestr(key, body)
        with self.assertRaisesRegex(ValueError, "member SHA-256"):
            package_records(stream.getvalue(), name, csv_sha)
