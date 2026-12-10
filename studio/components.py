"""Convert Studio component arguments to lossless JSON values."""

import math
from pathlib import Path

import numpy as np
import pandas as pd
from streamlit.components.v1 import declare_component

MAX_SAFE_INTEGER = 2**53 - 1
_canvas = declare_component(
    "mouseguard_canvas", path=str(Path(__file__).resolve().with_name("component"))
)


def json_value(value):
    if isinstance(value, (np.ndarray, pd.Index, pd.Series)):
        if isinstance(value, np.ndarray) and value.ndim == 0:
            return json_value(value[()])
        return [json_value(item) for item in value]
    if isinstance(value, np.floating):
        converted = float(value)
        if math.isfinite(converted) and value != type(value)(converted):
            raise ValueError("Floating-point value exceeds JavaScript precision")
        return json_value(converted)
    if isinstance(value, np.generic) and value.dtype.kind in ("b", "i", "u", "U"):
        return json_value(value.item())
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, int):
        if not -MAX_SAFE_INTEGER <= value <= MAX_SAFE_INTEGER:
            raise ValueError("Integer exceeds JavaScript safe integer range")
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Non-finite number in component arguments")
        return value
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        return {key: json_value(item) for key, item in value.items()}
    raise TypeError(f"Unsupported component value: {type(value).__name__}")


def canvas(*, key, on_change=None, **payload):
    return _canvas(key=key, on_change=on_change, **json_value(payload))
