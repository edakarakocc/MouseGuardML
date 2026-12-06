"""Export the recorded notebook results and verify the published model without fitting."""

import argparse
import ast
import json
import re
import shutil
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
)

from inference import CLASSES, FEATURES, MODEL_SHA256, ROOT, academic_root, load_model
from research import VARIANTS
from results import ALGORITHMS

SOURCE = "b1e784c8289bc0ee88261e81757afdcf97b6800c"
DATASET = "v5_window_15s"


def notebook(root, name):
    return json.loads((root / name).read_bytes())["cells"]


def output(cell):
    return "\n".join(
        "".join(item.get("text", item.get("data", {}).get("text/plain", [])))
        for item in cell["outputs"]
    )


def score(y, predicted):
    return {
        "accuracy": accuracy_score(y, predicted),
        "macro_f1": f1_score(y, predicted, average="macro"),
    }


def selection_runs(cell):
    saved = re.findall(
        r"^\s*(\d+)\s+(?:RandomForestClassifier|Pipeline|GradientBoostingClassifier)\s+([\d.]+)\s+([\d.]+)\s*$",
        output(cell),
        re.M,
    )
    if [int(row[0]) for row in saved] != list(range(len(VARIANTS) * len(ALGORITHMS))):
        raise ValueError("Unexpected recorded selection table")
    # The source stores SVM and KNN as Pipeline. The loop order identifies each.
    combinations = [
        (dataset, algorithm) for dataset in VARIANTS for algorithm in ALGORITHMS
    ]
    return [
        dict(
            dataset=dataset,
            algorithm=algorithm,
            split="validation",
            metrics=dict(accuracy=float(accuracy), macro_f1=float(f1)),
        )
        for (dataset, algorithm), (_, accuracy, f1) in zip(
            combinations, saved, strict=True
        )
    ]


def render_figures(directory, runs, study, stages, importance, permutation, matrix):
    import matplotlib.pyplot as plt

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(directory / f"{name}.png", dpi=260, facecolor="white")
        plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    labels = ["Tam", "2 sn", "5 sn", "10 sn", "15 sn", "30 sn", "Tıklama"]
    for ax, metric, title in zip(
        axes, ("accuracy", "macro_f1"), ("Accuracy", "Macro F1"), strict=True
    ):
        for algorithm in ALGORITHMS:
            values = [
                row["metrics"][metric] for row in runs if row["algorithm"] == algorithm
            ]
            ax.plot(labels, values, marker="o", label=algorithm)
        ax.set_ylabel(title)
        ax.grid(alpha=0.2)
    axes[0].set_title("Yedi deney ve dört algoritma · doğrulama")
    axes[0].legend(ncols=2)
    save(fig, "validation_comparison")

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(
        [trial["number"] for trial in study["trials"]],
        [trial["value"] for trial in study["trials"]],
        "o-",
        markersize=3,
    )
    ax.axhline(
        study["before"]["macro_f1"],
        color="#8b2345",
        linestyle="--",
        label="Temel model",
    )
    ax.set(xlabel="Optuna denemesi", ylabel="Macro F1", title="TPE · doğrulama")
    ax.legend()
    save(fig, "optuna_trials")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    frame = pd.DataFrame(stages)
    for ax, metric, title in zip(
        axes, ("macro_f1", "log_loss"), ("Macro F1", "Log loss"), strict=True
    ):
        for split, segment in frame.groupby("split", sort=False):
            ax.plot(segment.stage, segment[metric], label=split)
        ax.set(xlabel="Boosting aşaması", ylabel=title)
        ax.legend()
    save(fig, "training_stages")

    for values, name, title in (
        (importance, "feature_importance", "Safsızlık temelli önem · eğitilmiş model"),
        (
            permutation,
            "permutation_importance",
            "Permütasyon · doğrulama Macro F1 düşüşü",
        ),
    ):
        fig, ax = plt.subplots(figsize=(9, 4))
        ordered = sorted(values, key=values.get)
        ax.barh(ordered, [values[key] for key in ordered], color="#8b2345")
        ax.set_title(title)
        save(fig, name)

    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(matrix, cmap="PuRd")
    ax.set(
        xticks=range(3),
        yticks=range(3),
        xticklabels=CLASSES,
        yticklabels=CLASSES,
        xlabel="Tahmin",
        ylabel="Gerçek",
        title="15 saniye · test hata matrisi",
    )
    for y, row in enumerate(matrix):
        for x, value in enumerate(row):
            ax.text(
                x,
                y,
                value,
                ha="center",
                va="center",
                color="white" if value > 180 else "#1a191b",
            )
    save(fig, "confusion_test")


def export(directory, report_path, *, charts=False):
    academic = academic_root()
    selection = notebook(academic, "02_split_selection.ipynb")
    training = notebook(academic, "03_model_training.ipynb")
    runs = selection_runs(selection[3])
    study_output = output(training[3])
    records = re.findall(
        r"Trial (\d+) finished with value: ([\d.]+) and parameters: (\{[^}]+\})",
        study_output,
    )
    trials = [
        dict(number=int(number), value=float(value), params=ast.literal_eval(params))
        for number, value, params in records
    ]
    if [trial["number"] for trial in trials] != list(range(50)):
        raise ValueError("Incomplete Optuna history")
    best = max(trials, key=lambda trial: trial["value"])
    model = load_model()
    if any(model.get_params()[key] != val for key, val in best["params"].items()):
        raise ValueError("Model parameters differ from the recorded best trial")
    base = ROOT / "datasets/ml_ready_8features" / DATASET
    final = {}
    stages = []
    for split in ("train", "validation", "test"):
        table = pd.read_csv(base / f"{split}.csv")
        x, y = table[list(FEATURES)], table["label"]
        predicted = model.predict(x)
        observed = score(y, predicted)
        if split == "validation":
            after = observed
            if abs(after["macro_f1"] - best["value"]) > 1e-12:
                raise ValueError("Saved model and best trial disagree")
        if split == "test":
            expected = [
                float(re.search(pattern, output(training[5]))[1])
                for pattern in (r"Accuracy:\s+([\d.]+)", r"Macro F1 Score:\s+([\d.]+)")
            ]
            if any(
                abs(observed[key] - value) > 1e-12
                for key, value in zip(observed, expected, strict=True)
            ):
                raise ValueError("Saved model and recorded test metrics disagree")
            matrix = confusion_matrix(y, predicted, labels=CLASSES).tolist()
            by_class = classification_report(
                y, predicted, labels=CLASSES, output_dict=True
            )
            observed.update(
                precision=by_class["macro avg"]["precision"],
                recall=by_class["macro avg"]["recall"],
            )
            final = dict(
                dataset=DATASET,
                algorithm="Gradient Boosting",
                split="test",
                metrics=observed,
                confusion=dict(labels=list(CLASSES), counts=matrix),
            )
        else:
            for stage, (pred, probabilities) in enumerate(
                zip(
                    model.staged_predict(x), model.staged_predict_proba(x), strict=True
                ),
                1,
            ):
                stages.append(
                    dict(
                        split=split,
                        stage=stage,
                        macro_f1=f1_score(y, pred, average="macro"),
                        log_loss=log_loss(y, probabilities, labels=CLASSES),
                    )
                )
    before = next(
        row["metrics"]
        for row in runs
        if row["dataset"] == DATASET and row["algorithm"] == "Gradient Boosting"
    )
    importance = dict(
        zip(FEATURES, map(float, model.feature_importances_), strict=True)
    )
    permutation = {
        name: float(value)
        for name, value in re.findall(
            r"^\s*\d+\s+(\w+)\s+(-?[\d.]+)\s*$", output(training[8]), re.M
        )
    }
    if set(permutation) != set(FEATURES):
        raise ValueError("Missing recorded permutation importance")
    study = dict(
        dataset=DATASET,
        algorithm="Gradient Boosting",
        metric="macro_f1",
        direction="maximize",
        method="Optuna 5.1.0 · TPE, seed 42",
        trials=trials,
        best=best,
        before=before,
        after=after,
        search_space={
            "n_estimators": [50, 300],
            "learning_rate_log": [0.01, 0.3],
            "max_depth": [2, 8],
            "min_samples_split": [2, 20],
            "min_samples_leaf": [1, 10],
            "subsample": [0.6, 1.0],
        },
    )
    report = dict(
        schema=1,
        academic_commit=SOURCE,
        model_sha256=MODEL_SHA256,
        runs=[*runs, final],
        studies=[study],
        feature_importance=importance,
        permutation_importance=permutation,
        test_by_class={k: by_class[k] for k in CLASSES},
    )
    directory.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    shutil.copyfile(report_path, directory / "academic_results.json")
    shutil.copyfile(
        ROOT / "dataset_metadata/dataset_summary.csv", directory / "dataset_summary.csv"
    )
    pd.json_normalize(runs, sep="_").to_csv(
        directory / "validation_comparison.csv", index=False
    )
    pd.json_normalize(trials, sep="_").to_csv(
        directory / "optuna_trials.csv", index=False
    )
    pd.DataFrame(stages).to_csv(directory / "training_stages.csv", index=False)
    pd.DataFrame(report["test_by_class"]).T.rename_axis("class").to_csv(
        directory / "test_by_class.csv"
    )
    pd.DataFrame(matrix, index=CLASSES, columns=CLASSES).rename_axis(
        "true_class"
    ).to_csv(directory / "confusion_test.csv")
    pd.DataFrame(
        {
            "feature_importance": importance,
            "permutation_validation_macro_f1": permutation,
        }
    ).rename_axis("feature").to_csv(directory / "importance.csv")
    for name in (
        "datasetSelection",
        "Learningcurve",
        "Loss",
        "featureImportance",
        "permutationImportance",
        "confusionMatrix",
    ):
        shutil.copyfile(
            academic / "outputs" / f"{name}.png", directory / f"eda_{name}.png"
        )
    if charts:
        render_figures(directory, runs, study, stages, importance, permutation, matrix)
    print(json.dumps(final, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--charts", action="store_true")
    args = parser.parse_args()
    export(args.output, args.report, charts=args.charts)
