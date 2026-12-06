"""Check the trusted model, Eda's unchanged FastAPI app, and archived features."""

import importlib.util
import math

import pandas as pd
from fastapi.testclient import TestClient

import research
from inference import (
    CLASSES,
    FEATURES,
    ROOT,
    academic_root,
    capture_features,
    load_model,
    predict,
)


def main():
    load_model()  # Authenticate the file before api.py opens the same local snapshot.
    spec = importlib.util.spec_from_file_location(
        "academic_api", academic_root() / "api.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    variant = "v5_window_15s"
    frame = pd.read_csv(
        ROOT / "datasets/ml_ready_8features" / variant / "test.csv",
        float_precision="round_trip",
    )
    samples = [int(i) for i in frame.groupby("label").head(3).index]
    with TestClient(module.app) as client:
        assert client.get("/").json()["status"] == "running"
        info = client.get("/model-info").json()
        assert tuple(info["features"]) == FEATURES and tuple(info["classes"]) == CLASSES
        inputs = frame.loc[:, list(FEATURES)].to_dict("records")
        for row in inputs:
            response = client.post("/predict", json=row)
            response.raise_for_status()
            observed, probabilities = predict(row)
            result = response.json()
            assert result["prediction"] == observed
            assert result["probabilities"] == probabilities
            assert math.isclose(sum(probabilities.values()), 1)
    manifests = research.linked(research.root(), variant, "test")
    for index in samples:
        trace = research.trace_for(
            research.root(), manifests.loc[index], "", variant=variant
        )
        calculated = capture_features(trace.points).iloc[0]
        pd.testing.assert_series_equal(
            calculated,
            frame.loc[index, list(FEATURES)].astype(float),
            check_names=False,
            check_exact=False,
            atol=1e-12,
            rtol=1e-12,
        )
    print(
        f"{len(inputs)} FastAPI/model pairs and {len(samples)} archived feature windows matched"
    )


if __name__ == "__main__":
    main()
