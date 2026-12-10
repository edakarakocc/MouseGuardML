"""Bounded, read-only access to a reviewed trajectory package."""

import hashlib
import json
import os
import re
from collections import Counter
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile
from zlib import error as CompressionError

import research as data
from traces import make_trace

SCHEMA = 1
SEED = 20261210
PER_CLASS = 5
SOURCE = "https://m4d.iti.gr/web-bot-detection-dataset/"
LICENSE = "https://creativecommons.org/licenses/by-nc-sa/2.0/"
PAPER = "https://doi.org/10.1145/3447815"
ATTRIBUTION = (
    "Web Bot Detection Dataset (2021). Christos Iliou, Theodoros Kostoulas, "
    "Theodora Tsikrika, Vasilis Katos, Stefanos Vrochidis, and Ioannis Kompatsiaris."
)
ADAPTATION = "Stratified sample of original event windows with relative millisecond timestamps and source identifiers omitted."
DEFAULT_PATH = data.ROOT / "studio/trajectory_data/mouseguard-sample.zip"
BUNDLED_SHA256 = "c7f9acee368027a57269c0474ff31f24327539d2a82baa580bdf0dd9d9a10312"
GROUPS = tuple(
    f"{variant}/{split}.json" for variant in data.VARIANTS for split in data.SPLITS
)
MAX_ARCHIVE_BYTES = 16 * 1024 * 1024
MAX_MEMBER_BYTES = 16 * 1024 * 1024


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def read_bounded(stream):
    payload = stream.read(MAX_ARCHIVE_BYTES + 1)
    if len(payload) > MAX_ARCHIVE_BYTES:
        raise ValueError("Trajectory package exceeds the byte limit")
    return payload


@lru_cache(maxsize=2)
def local_bytes(path, modified_ns, size):
    with path.open("rb") as stream:
        return read_bounded(stream)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@lru_cache(maxsize=2)
def remote_bytes(url, expected):
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or not re.fullmatch(r"[a-f0-9]{64}", expected)
    ):
        raise ValueError("Remote trajectory package requires HTTPS and a SHA-256 pin")
    # Handle only the configured HTTPS object. Redirects are not followed.
    opener = build_opener(NoRedirect())
    request = Request(url, method="GET")
    try:
        with opener.open(request, timeout=10) as response:
            if response.geturl() != url:
                raise ValueError("Use the final HTTPS object URL")
            payload = read_bounded(response)
    except OSError:
        raise ValueError(
            "The remote trajectory package could not be downloaded"
        ) from None
    if digest(payload) != expected:
        raise ValueError("Remote trajectory package SHA-256 mismatch")
    return payload


def configured_package():
    path = os.getenv("MOUSEGUARD_TRAJECTORY_PACKAGE")
    url = os.getenv("MOUSEGUARD_TRAJECTORY_URL")
    expected = os.getenv("MOUSEGUARD_TRAJECTORY_SHA256", "").lower()
    if path and url:
        raise ValueError("Set one trajectory package location")
    if url:
        return remote_bytes(url, expected)
    source = Path(path).expanduser() if path else DEFAULT_PATH
    if not source.is_absolute():
        source = data.ROOT / source
    if not path and not source.is_file():
        return None
    bundled = source.resolve() == DEFAULT_PATH.resolve()
    info = source.stat()
    payload = local_bytes(source, info.st_mtime_ns, info.st_size)
    if bundled or expected:
        actual = digest(payload)
        if (bundled and actual != BUNDLED_SHA256) or (expected and actual != expected):
            raise ValueError("Local trajectory package SHA-256 mismatch")
    return payload


def member(archive, name, limit):
    info = archive.getinfo(name)
    if info.file_size > limit:
        raise ValueError("Trajectory package member exceeds the byte limit")
    with archive.open(info) as stream:
        payload = stream.read(limit + 1)
    if len(payload) != info.file_size:
        raise ValueError("Invalid trajectory package member size")
    return payload


@lru_cache(maxsize=2)
def package_manifest(payload):
    try:
        with ZipFile(BytesIO(payload)) as archive:
            names = archive.namelist()
            if len(names) != len(GROUPS) + 1 or set(names) != {
                "manifest.json",
                *GROUPS,
            }:
                raise ValueError("Invalid trajectory package member list")
            meta = json.loads(member(archive, "manifest.json", 64 * 1024))
    except (BadZipFile, RuntimeError, NotImplementedError, CompressionError):
        raise ValueError("Invalid trajectory package ZIP") from None
    if (
        not isinstance(meta, dict)
        or set(meta)
        != {
            "schema",
            "seed",
            "per_class",
            "source",
            "license",
            "paper",
            "attribution",
            "adaptation",
            "groups",
        }
        or type(meta["schema"]) is not int
        or meta["schema"] != SCHEMA
        or meta["seed"] != SEED
        or meta["per_class"] != PER_CLASS
        or (meta["source"], meta["license"], meta["paper"]) != (SOURCE, LICENSE, PAPER)
        or meta["attribution"] != ATTRIBUTION
        or meta["adaptation"] != ADAPTATION
        or not isinstance(meta["groups"], dict)
        or set(meta["groups"]) != set(GROUPS)
    ):
        raise ValueError("Invalid trajectory package manifest")
    return meta["groups"]


@lru_cache(maxsize=4)
def package_records(payload, name, csv_sha):
    info = package_manifest(payload)[name]
    if (
        not isinstance(info, dict)
        or set(info) != {"csv_sha256", "sha256"}
        or info["csv_sha256"] != csv_sha
    ):
        raise ValueError("Trajectory package does not match the experiment CSV")
    try:
        with ZipFile(BytesIO(payload)) as archive:
            body = member(archive, name, MAX_MEMBER_BYTES)
    except (BadZipFile, RuntimeError, NotImplementedError, CompressionError):
        raise ValueError("Invalid trajectory package member") from None
    if digest(body) != info["sha256"]:
        raise ValueError("Trajectory package member SHA-256 mismatch")
    records = json.loads(body)
    if not isinstance(records, list) or len(records) != PER_CLASS * len(data.CLASSES):
        raise ValueError("Invalid trajectory group size")
    traces = {}
    for row in records:
        if not isinstance(row, dict) or set(row) != {
            "row",
            "label",
            "window_ms",
            "points",
            "clicks",
        }:
            raise ValueError("Invalid trajectory record fields")
        index, label, duration = row["row"], row["label"], row["window_ms"]
        if (
            type(index) is not int
            or index < 0
            or index in traces
            or label not in data.CLASSES
            or type(duration) is not int
            or not 0 < duration <= 24 * 60 * 60 * 1000
        ):
            raise ValueError("Invalid trajectory record index, label or duration")
        trace = make_trace(
            "",
            "archive",
            row["points"],
            row["clicks"],
            unit="ms",
            ticks_per_second=1000,
            window_ms=duration,
            label=label,
        )
        if not trace.points or any(
            type(value) is not int
            for event in (*trace.points, *trace.clicks)
            for value in event[:3]
        ):
            raise ValueError(
                "Trajectory events must preserve integer coordinates and milliseconds"
            )
        last = max(trace.points[-1][2], trace.clicks[-1][2] if trace.clicks else 0)
        # A full session includes its final event, while segments are half-open.
        if last > duration or (
            last == duration and not name.startswith(f"{data.FULL}/")
        ):
            raise ValueError("Trajectory event outside its window")
        traces[index] = trace
    if Counter(trace.label for trace in traces.values()) != dict.fromkeys(
        data.CLASSES, PER_CLASS
    ):
        raise ValueError("Trajectory group class counts do not match the sample quota")
    return traces
