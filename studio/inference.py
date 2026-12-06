"""Local inference using the reviewed artifact and Eda's original feature cells."""

from functools import lru_cache
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
from pathlib import Path
import os

import pandas as pd

from research import FEATURES as RESEARCH_FEATURES
from traces import make_trace

ROOT = Path(__file__).resolve().parents[1]
FEATURES = tuple(RESEARCH_FEATURES)
CLASSES = ("advanced_bot", "human", "moderate_bot")
WINDOW_MS = 15_000
MODEL_VERSION = "1.9.1"
MODEL_SHA256 = "d386a4a1849e88486904a22589cb9edd1af8a22af7d9c7560a4dac311c71aef9"


class ModelUnavailable(RuntimeError):
    pass


class InsufficientMovement(ValueError):
    pass


def academic_root():
    return Path(os.environ.get("MOUSEGUARD_ACADEMIC_ROOT") or ROOT)


@lru_cache(maxsize=1)
def trusted_model(payload):
    if sha256(payload).hexdigest() != MODEL_SHA256:
        raise ModelUnavailable("Model SHA-256 mismatch")
    try:
        if version("scikit-learn") != MODEL_VERSION:
            raise ModelUnavailable("Unexpected scikit-learn version")
        import joblib
    except (PackageNotFoundError, ImportError) as error:
        raise ModelUnavailable("Inference dependency missing") from error
    model = joblib.load(BytesIO(payload))
    if tuple(model.feature_names_in_) != FEATURES or tuple(model.classes_) != CLASSES:
        raise ModelUnavailable("Unexpected model schema")
    return model


def load_model():
    path = academic_root() / "outputs/gradient_boosting_model.pkl"
    try:
        payload = path.read_bytes()
    except OSError as error:
        raise ModelUnavailable("Model file is unavailable") from error
    return trusted_model(payload)


@lru_cache(maxsize=1)
def feature_cells():
    spec = spec_from_file_location(
        "mouseguard_reference", ROOT / "dataset_tools/reference.py"
    )
    reference = module_from_spec(spec)
    spec.loader.exec_module(reference)
    if tuple(reference.MOVEMENT_COLUMNS[:-1]) != FEATURES:
        raise ValueError("Unexpected original feature order")
    return reference.calculate, reference.load_cells(ROOT, (15, 18))


def capture_features(points):
    points = make_trace("", "live", points).points
    if any(type(value) is not int for point in points for value in point):
        raise ValueError("Expected integer CSS pixels and milliseconds")
    if any(t >= WINDOW_MS for _, _, t in points):
        raise ValueError("Event outside the capture window")
    if len(points) < 20 or len({t for _, _, t in points}) < 3:
        raise InsufficientMovement(
            "At least 20 movements and two positive deltas are required"
        )
    record = {
        "label": "",
        "mousemove_times": ",".join(str(t) for _, _, t in points),
        "mousemove_total_behaviour": "".join(f"[{x},{y}]" for x, y, _ in points),
        "total_behaviour": "",
    }
    calculate, cells = feature_cells()
    return calculate(cells, [record], columns=list(FEATURES))


def predict(features):
    frame = pd.DataFrame([features], columns=list(FEATURES))
    model = load_model()
    label = str(model.predict(frame)[0])
    probabilities = dict(
        zip(CLASSES, map(float, model.predict_proba(frame)[0]), strict=True)
    )
    return label, probabilities
