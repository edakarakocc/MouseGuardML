"""Display-only boundary for an evaluation produced by the academic code."""

import json
import os
from hashlib import file_digest
from pathlib import Path

METRICS = {"accuracy": "Accuracy", "macro_f1": "Macro F1", "roc_auc": "ROC AUC"}
LABELS = ("human", "moderate_bot", "advanced_bot")


def read_report():
    location = os.getenv("MOUSEGUARD_MODEL_REPORT")
    if not location:
        return None
    path = Path(location)
    with path.open(encoding="utf-8") as report:
        payload = report.read(65_537)
    if len(payload) > 65_536:
        raise ValueError("Değerlendirme raporu 64 KiB sınırını aşıyor.")
    data = json.loads(payload)
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise ValueError("Değerlendirme raporunun şeması desteklenmiyor.")
    name, version, split = (data.get(key) for key in ("model", "version", "split"))
    if not all(
        isinstance(value, str) and 0 < len(value.strip()) <= 120
        for value in (name, version, split)
    ):
        raise ValueError("Model adı, sürümü ve değerlendirme ayrımı gerekli.")
    metrics = data.get("metrics")
    if (
        not isinstance(metrics, dict)
        or not metrics
        or not all(
            key in METRICS and type(value) in (int, float) and 0 <= value <= 1
            for key, value in metrics.items()
        )
    ):
        raise ValueError("Model metrikleri geçersiz.")
    matrix = data.get("confusion")
    if matrix is not None and (
        not isinstance(matrix, dict)
        or not isinstance(matrix.get("labels"), list)
        or len(matrix["labels"]) != len(LABELS)
        or any(label not in LABELS for label in matrix["labels"])
        or len(set(matrix["labels"])) != len(LABELS)
        or not isinstance(matrix.get("counts"), list)
        or len(matrix["counts"]) != len(LABELS)
        or any(
            not isinstance(row, list)
            or len(row) != len(LABELS)
            or any(type(value) is not int or not 0 <= value <= 10**9 for value in row)
            for row in matrix["counts"]
        )
    ):
        raise ValueError(
            "Confusion matrix boyutu, sınıf etiketleri veya sayıları geçersiz."
        )
    return data


def read_artifact_metadata():
    location = os.getenv("MOUSEGUARD_MODEL_ARTIFACT")
    if not location:
        return None
    path = Path(location)
    metadata = path.stat()
    if not path.is_file() or metadata.st_size > 256 * 1024**2:
        raise ValueError(
            "Model artefaktı düzenli bir dosya olmalı ve 256 MiB sınırını aşmamalı."
        )
    with path.open("rb") as artifact:
        digest = file_digest(artifact, "sha256").hexdigest()
    return path.name, metadata.st_size, digest
