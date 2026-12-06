"""MouseGuard ML Research Studio."""

import logging
from dataclasses import replace
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import research as data
from components import canvas
from design import (
    EXPERIMENTS,
    class_filter,
    compact_stats,
    empty,
    experiment,
    feature_table,
    split_control,
)
from inference import (
    WINDOW_MS,
    InsufficientMovement,
    ModelUnavailable,
    academic_root,
    capture_features,
    predict,
)
from interface import (
    PAGES,
    asset,
    correlation,
    distribution,
    facts,
    heading,
    icon,
    navigate,
    note,
    people,
    plot,
    shell,
)
from model import METRICS as LEGACY_METRICS
from model import read_artifact_metadata, read_report
from portal import landing
from results import ALGORITHMS, METRICS, read_results
from traces import read_browser_recording

HERE = Path(__file__).resolve().parent
HERO_SCRIPT = (HERE / "hero.js").read_text(encoding="utf-8")
LOGGER = logging.getLogger("mouseguard.studio")
DATA_ERRORS = (OSError, ValueError, KeyError, TypeError, OverflowError)
SOURCES = ("live", "lab")


def text_table(frame):
    st.html(
        '<div class="research-table" tabindex="0">'
        + frame.to_html(
            index=False, border=0, escape=True, float_format=lambda x: f"{x:.5g}"
        )
        + "</div>"
    )


def show_traces(traces, ui, key, *, compact=False):
    if not traces:
        return
    canvas(
        view="trajectory",
        identity=key + "/" + ui.lang,
        dark=ui.dark,
        lang=ui.lang,
        compact=compact,
        traces=[trace.component_data() for trace in traces],
        key=key,
    )


def absent_trajectory(ui):
    note(
        ui.t(
            "Olay dosyaları veya doğrulanmış segment bağlantıları bulunamadı. Yörünge için yerel araştırma arşivini bağlayın.",
            "Event files or verified segment links are unavailable. Connect the local research archive to view trajectories.",
        )
    )


def with_fallback(action, ui, *, warn=False):
    try:
        return action()
    except DATA_ERRORS:
        LOGGER.debug("Research data could not be read or verified", exc_info=True)
        if warn:
            st.warning(
                ui.t(
                    "Araştırma dosyaları okunamadı veya doğrulanamadı.",
                    "The research files could not be read or verified.",
                )
            )
        return None


# Zero-based rows of verified Phase 2 five-second training segments.
# Display choices only. See the Studio guide for the selection procedure.
PREVIEW_ROWS = {"human": 7606, "moderate_bot": 6259, "advanced_bot": 6059}


def preview_index(rows, label, variant, split):
    candidate = PREVIEW_ROWS[label]
    if (
        (variant, split) == (data.SHORT, "train")
        and candidate in rows.index
        and rows.at[candidate, "label"] == label
    ):
        return candidate
    return rows.index[rows.label.eq(label)][0]


def preview_note(ui):
    return ui.t(
        "Varsayılan örnekler · Phase 2, eğitim, 5 s. Sınıf başına en az 4 s ve 50 hareket içeren orta mesafeli, iki eksende belirgin yörüngeler.",
        "Defaults · Phase 2, train, 5 s. Mid-distance recordings per class with at least 4 s, 50 movements, and visible spread in both axes.",
    )


def representative(base, ui):
    rows = data.compare_rows(base, data.SHORT, "train", "phase2")
    if rows is None:
        return []
    return [
        data.trace_for(
            base,
            rows.loc[preview_index(rows, label, data.SHORT, "train")],
            ui.label(label),
            variant=data.SHORT,
        )
        for label in data.CLASSES
        if rows.label.eq(label).any()
    ]


def overview(ui, base):
    heading(ui.name(PAGES, "overview"), "", compact=True)
    summary = with_fallback(lambda: data.summary(base), ui, warn=True)
    if summary is not None:
        totals = summary.loc[summary.variant.eq(data.FULL)]
        stats = [
            (ui.t("Oturum", "Sessions"), int(totals.sessions.sum())),
            (
                ui.t("Deneysel örnek", "Experimental samples"),
                int(summary.samples.sum()),
            ),
            (ui.t("Veri seti", "Datasets"), summary.variant.nunique()),
            (ui.t("Hareket özelliği", "Movement features"), len(data.FEATURES)),
            (ui.t("Sınıf", "Classes"), len(data.CLASSES)),
        ]
        counts = summary.groupby("split").samples.sum()
        items = [
            (ui.name(data.SPLITS, split), int(counts[split])) for split in data.SPLITS
        ]
        values = "".join(
            f"<div><dt>{label}</dt><dd>{ui.n(value)}</dd></div>"
            for label, value in stats
        )
        legend = "".join(
            f"<span><i></i>{label} <b>{ui.n(count)}</b></span>"
            for label, count in items
        )
        total = sum(count for _, count in items)
        if total:
            bars = "".join(
                f'<span style="width:{count / total:.6%}"></span>' for _, count in items
            )
            st.html(
                f'<section class="research-summary"><dl>{values}</dl><div class="split-bar" aria-hidden="true">{bars}</div>'
                f'<div class="split-labels">{legend}</div></section>'
            )
    st.subheader(ui.t("Gerçek yörüngeler", "Recorded trajectories"))
    traces = with_fallback(lambda: representative(base, ui), ui)
    if traces:
        show_traces(traces, ui, "overview-preview", compact=True)
        st.caption(preview_note(ui))
    else:
        absent_trajectory(ui)
    st.caption(
        ui.t(
            "Örnek sayısı yedi deneyin satır toplamıdır.",
            "Sample count is the row total across the seven experiments.",
        )
    )


def columns_for(ui, frame):
    return frame.assign(label=frame.label.map(ui.label)).rename(
        columns={
            "label": ui.t("Sınıf", "Class"),
            **{key: ui.feature(key) for key in data.FEATURES},
        }
    )


def inspect_row(variant, split, label, index):
    st.session_state.requested_trace = (variant, split, label, index)
    navigate("trajectories")


def datasets(ui, base):
    heading(ui.name(PAGES, "datasets"), "", compact=True)
    with st.container(key="experiment-controls", horizontal=True):
        variant = experiment(ui, "dataset-variant")
        split = split_control(ui, "dataset-split")
    result = with_fallback(lambda: data.features(base, variant, split), ui, warn=True)
    if result is None:
        return
    features, _ = result
    report = with_fallback(lambda: data.summary(base), ui)
    if report is not None:
        counts = report.loc[report.variant.eq(variant)].set_index("split").samples
        compact_stats(
            [
                (ui.t("Örnek", "Samples"), counts.sum()),
                *[(ui.name(data.SPLITS, key), counts[key]) for key in data.SPLITS],
            ],
            ui,
        )
    with st.container(
        horizontal=True, vertical_alignment="center", key="dataset-filters"
    ):
        labels = class_filter(ui)
        query = (
            st.text_input(
                ui.t(
                    "Sınıf, sıra veya özellik değeri ara",
                    "Search class, row, or feature value",
                ),
                placeholder=ui.t(
                    "Sınıf, sıra veya değer ara", "Search class, row or value"
                ),
                label_visibility="collapsed",
                width=290,
            )
            .casefold()
            .strip()
        )
    subset = features.loc[features.label.isin(labels)]
    if query:
        localized = subset.label.map(ui.label).str.casefold()
        matches = localized.str.contains(
            query, regex=False
        ) | subset.label.str.contains(query, regex=False)
        matches |= subset.index.to_series().add(1).astype(str).eq(query.lstrip("#"))
        for column in data.FEATURES:
            matches |= subset[column].astype(str).str.contains(query, regex=False)
        subset = subset[matches]
    if subset.empty:
        empty(
            ui.t("Sonuç yok", "No results"),
            ui.t(
                "Aramayı veya sınıf seçimini değiştirin.",
                "Change the search or class selection.",
            ),
            "datasets",
        )
        return
    table_tab, distribution_tab, correlation_tab = st.tabs(
        [
            ui.t("Veri tablosu", "Data table"),
            ui.t("Dağılımlar", "Distributions"),
            ui.t("Korelasyon", "Correlation"),
        ]
    )
    with table_tab:
        links = with_fallback(lambda: data.linked(base, variant, split), ui)

        def open_trace(index):
            inspect_row(variant, split, links.at[index, "label"], index)

        feature_table(
            canvas,
            subset,
            ui,
            (variant, split, tuple(labels), query, ui.lang),
            open_trace if links is not None else None,
        )
    with distribution_tab:
        by_class = subset.groupby("label").size().rename("samples").reset_index()
        distribution(by_class, ui)
        feature = st.selectbox(
            ui.t("Hareket özelliği", "Movement feature"),
            tuple(data.FEATURES),
            format_func=ui.feature,
        )
        bins = pd.cut(subset[feature], bins=32)
        counts = subset.groupby(["label", bins], observed=True).size()
        fig = go.Figure()
        for label, color in zip(data.CLASSES, ui.colors, strict=True):
            if label not in counts.index.get_level_values(0):
                continue
            values = counts[label]
            fig.add_bar(
                x=[b.mid for b in values.index],
                width=[b.length for b in values.index],
                y=values.to_list(),
                marker_color=color,
                name=ui.label(label),
                opacity=0.65,
            )
        fig.update_layout(barmode="overlay")
        fig.update_xaxes(title=ui.feature(feature))
        fig.update_yaxes(title=ui.t("Örnek", "Samples"))
        plot(fig, ui)
    with correlation_tab:
        st.caption(
            ui.t(
                "Filtrelenen sekiz hareket özelliği için Pearson korelasyonu.",
                "Pearson correlation for the filtered movement features.",
            )
        )
        correlation(subset, ui)


def trajectories(ui, base):
    heading(ui.name(PAGES, "trajectories"), "", compact=True)
    request = st.session_state.pop("requested_trace", None)
    if request:
        experiment_key, partition, label, index = request
        st.session_state["trace-variant"] = experiment_key
        st.session_state["trace-split"] = partition
        st.session_state[f"trace-{experiment_key}-{partition}-{label}"] = index
    with st.container(key="experiment-controls", horizontal=True):
        variant = experiment(ui, "trace-variant")
        split = split_control(ui, "trace-split")
    rows = with_fallback(lambda: data.linked(base, variant, split), ui)
    if rows is None or rows.empty:
        absent_trajectory(ui)
    else:
        features = data.features(base, variant, split)[0]
        options = {
            label: rows.index[rows.label.eq(label)].tolist() for label in data.CLASSES
        }
        payloads, indices = [], []
        slot = "trajectory-workbench"
        for label, candidates in options.items():
            if not candidates:
                continue
            key = f"trace-{variant}-{split}-{label}"
            selected = st.session_state.get(key)
            if selected not in candidates:
                selected = preview_index(rows, label, variant, split)
            row = rows.loc[selected]
            trace = with_fallback(
                lambda row=row, label=label: data.trace_for(
                    base, row, ui.label(label), variant=variant
                ),
                ui,
                warn=True,
            )
            if trace:
                payloads.append(
                    dict(trace.component_data(), options=candidates, selected=selected)
                )
                indices.append(selected)
        if payloads:
            identity = repr((variant, split, ui.lang, indices))

            def changed():
                event = st.session_state.get(slot)
                if (
                    not isinstance(event, dict)
                    or event.get("identity") != identity
                    or event.get("action") != "trace"
                ):
                    return
                label, value = event.get("label"), event.get("index")
                if (
                    isinstance(label, str)
                    and label in options
                    and type(value) is int
                    and value in options[label]
                ):
                    st.session_state[f"trace-{variant}-{split}-{label}"] = value

            canvas(
                view="trajectory",
                key=slot,
                identity=identity,
                dark=ui.dark,
                lang=ui.lang,
                traces=payloads,
                on_change=changed,
            )
            with st.expander(ui.t("Kayıt özellikleri", "Record features")):
                text_table(columns_for(ui, features.loc[indices]))
    local = [source for source in SOURCES if f"recording_{source}" in st.session_state]
    if local:
        picked = st.multiselect(
            ui.t(
                "Bellekteki canlı ve sentetik kayıtlar",
                "In-memory live and synthetic recordings",
            ),
            local,
            default=local,
            format_func=lambda src: (
                ui.t("Canlı kayıt", "Live recording")
                if src == "live"
                else ui.t("Sentetik kayıt", "Synthetic recording")
            ),
        )
        captures = [
            replace(
                st.session_state[f"recording_{src}"],
                title=ui.t("Canlı kayıt", "Live recording")
                if src == "live"
                else ui.t("Sentetik kayıt", "Synthetic recording"),
            )
            for src in picked
        ]
        show_traces(captures, ui, "saved-" + "-".join(picked))


def window_figure(origin, full, accepted, rejected, ui):
    fig = go.Figure()
    for frame, name, color in (
        (accepted, ui.t("Kabul", "Accepted"), ui.colors[0]),
        (rejected, ui.t("Elenen", "Rejected"), ui.colors[2]),
    ):
        shown = frame.dropna(subset=["start_ms", "end_ms"])
        starts = (shown.start_ms - origin) / 1000
        durations = (shown.end_ms - shown.start_ms) / 1000
        fig.add_bar(
            y=[name] * len(shown),
            x=durations,
            base=starts,
            orientation="h",
            customdata=[[int(i)] if frame is accepted else [-1] for i in shown.index],
            marker_color=color,
            name=name,
            showlegend=False,
            hovertemplate="%{base:.2f} s + %{x:.2f} s<extra>%{fullData.name}</extra>",
            selected={"marker": {"opacity": 1}},
            unselected={"marker": {"opacity": 0.42}},
        )
    fig.update_layout(barmode="overlay", dragmode=False, clickmode="event+select")
    end = max((full.end_ms - origin) / 1000, 1)
    fig.update_xaxes(
        range=[0, end], title=ui.t("Oturum zamanı (s)", "Session time (s)")
    )
    fig.update_yaxes(autorange="reversed")
    return fig


REASONS = {
    "below_20_moves": ("20 hareketin altında", "Fewer than 20 movements"),
    "below_2_positive_deltas": (
        "İkiden az pozitif zaman farkı",
        "Fewer than two positive time differences",
    ),
    "partial_tail": ("Eksik son pencere", "Incomplete trailing window"),
    "no_click_clock": ("Tıklama saati yok", "Missing click timestamp"),
}


def segmentation(ui, base):
    heading(ui.name(PAGES, "segmentation"), "", compact=True)
    with st.container(key="experiment-controls", horizontal=True):
        variant = experiment(ui, "segment-variant")
        split = split_control(ui, "segment-split")
    summary = with_fallback(lambda: data.summary(base), ui, warn=True)
    full_rows = with_fallback(lambda: data.linked(base, data.FULL, split), ui)
    all_windows = with_fallback(lambda: data.linked(base, variant, split), ui)
    rejected = with_fallback(lambda: data.rejections(base), ui)
    if full_rows is None or all_windows is None or rejected is None:
        absent_trajectory(ui)
    else:
        if variant == data.CLICK:
            full_rows = full_rows.loc[full_rows.session_id.isin(all_windows.session_id)]
        if full_rows.empty:
            empty(
                ui.t("Oturum yok", "No session"),
                ui.t(
                    "Bu ayrımda doğrulanmış kayıt bulunamadı.",
                    "No verified records in this split.",
                ),
                "segmentation",
            )
        else:
            segment_session(ui, base, full_rows, all_windows, rejected, variant, split)
    if summary is not None:
        with st.expander(
            ui.t("Deney karşılaştırması", "Experiment comparison"),
            expanded=full_rows is None,
        ):
            totals = summary.groupby("variant").samples.sum().reindex(data.VARIANTS)
            left, right = st.columns(2)
            with left:
                st.subheader(ui.t("Pencere ve örnek sayısı", "Windows and samples"))
                fig = go.Figure(
                    go.Bar(
                        x=[ui.name(EXPERIMENTS, v) for v in totals.index],
                        y=totals,
                        marker_color="#8B2345",
                    )
                )
                plot(fig, ui, height=245)
            with right:
                st.subheader(ui.t("Sınıf dağılımı", "Class distribution"))
                mix = summary.loc[
                    summary.variant.eq(variant) & summary.split.eq(split),
                    list(data.CLASSES),
                ].iloc[0]
                distribution(
                    mix.rename("samples").rename_axis("label").reset_index(), ui
                )


def segment_session(ui, base, full_rows, windows, rejected, variant, split):
    index = st.selectbox(
        ui.t("Oturum", "Session"),
        full_rows.index,
        format_func=lambda n: f"{ui.label(full_rows.at[n, 'label'])} · #{n + 1}",
        key=f"segment-session-{split}-{variant}",
        width=260,
    )
    full = full_rows.loc[index]
    accepted = windows.loc[windows.session_id.eq(full.session_id)]
    dropped = rejected.loc[
        rejected.session_id.eq(full.session_id) & rejected.variant.eq(variant)
    ]
    selection_key = f"segment:{variant}:{split}:{index}"
    compact_stats(
        [
            (ui.t("Kabul", "Accepted"), len(accepted)),
            (ui.t("Elenen", "Rejected"), len(dropped)),
        ],
        ui,
    )
    sample = None
    if variant != data.FULL:
        if not accepted.empty:
            st.caption(
                ui.t(
                    "Zaman çizelgesinde kabul edilen bir pencereye tıklayın.",
                    "Click an accepted window on the timeline.",
                )
            )
        picked = plot(
            window_figure(full.start_ms, full, accepted, dropped, ui),
            ui,
            height=155,
            key=selection_key,
            on_select="rerun",
            selection_mode="points",
        )
        points = picked.selection.points
        stamp = tuple(point.get("customdata", [-1])[0] for point in points)
        widget = f"{selection_key}:row"
        previous = st.session_state.get(f"{selection_key}:points", ())
        if stamp != previous:
            st.session_state[f"{selection_key}:points"] = stamp
            if stamp and stamp[-1] in accepted.index:
                st.session_state[widget] = stamp[-1]
        if not accepted.empty:
            sample = st.selectbox(
                ui.t("Segment", "Segment"),
                accepted.index,
                key=widget,
                width=260,
                format_func=lambda n: (
                    f"#{n + 1} · {(accepted.at[n, 'start_ms'] - full.start_ms) / 1000:g} s"
                ),
            )
    original = with_fallback(
        lambda: data.trace_for(base, full, ui.t("Özgün oturum", "Original session")),
        ui,
        warn=True,
    )
    selected = (
        with_fallback(
            lambda: data.trace_for(
                base,
                accepted.loc[sample],
                ui.t("Seçilen segment", "Selected segment"),
                variant=variant,
            ),
            ui,
            warn=True,
        )
        if sample is not None
        else None
    )
    show_traces(
        [trace for trace in (original, selected) if trace],
        ui,
        f"{selection_key}:{sample}",
        compact=True,
    )
    if sample is not None or not dropped.empty:
        with st.expander(
            ui.t("Kayıt ve dışlama detayları", "Record and exclusion details")
        ):
            if sample is not None:
                text_table(
                    columns_for(
                        ui, data.features(base, variant, split)[0].iloc[[sample]]
                    )
                )
            if not dropped.empty:
                counts = (
                    dropped.reason.value_counts()
                    .rename_axis(ui.t("Neden", "Reason"))
                    .reset_index(name=ui.t("Pencere", "Windows"))
                )
                counts.iloc[:, 0] = counts.iloc[:, 0].map(
                    lambda reason: (
                        ui.name(REASONS, reason) if reason in REASONS else reason
                    )
                )
                text_table(counts)


def metric_name(ui, key):
    names = {
        "accuracy": "Doğruluk",
        "precision": "Kesinlik",
        "recall": "Duyarlılık",
        "training_seconds": "Eğitim süresi (s)",
    }
    return ui.t(
        names.get(key, METRICS[key]),
        "Training time (s)" if key == "training_seconds" else METRICS[key],
    )


def model_figures(ui):
    figures = (
        (
            "Learningcurve.png",
            ui.t(
                "Aşamalı Macro F1 · eğitim ve doğrulama",
                "Staged Macro F1 · train and validation",
            ),
        ),
        (
            "Loss.png",
            ui.t("Log loss · eğitim ve doğrulama", "Log loss · train and validation"),
        ),
        (
            "featureImportance.png",
            ui.t(
                "Özellik önemi · eğitilmiş model",
                "Impurity-based importance · fitted model",
            ),
        ),
        (
            "permutationImportance.png",
            ui.t(
                "Permütasyon önemi · doğrulama Macro F1",
                "Permutation importance · validation Macro F1",
            ),
        ),
    )
    for filename, caption in figures:
        path = academic_root() / "outputs" / filename
        if path.is_file():
            st.image(str(path), caption=caption)
        else:
            st.markdown(
                f"[{caption}](https://github.com/edakarakocc/MouseGuardML/blob/"
                f"b1e784c8289bc0ee88261e81757afdcf97b6800c/outputs/{filename})"
            )


def model_page(ui):
    heading(ui.name(PAGES, "models"), "", compact=True)
    runs = with_fallback(
        lambda: read_results("MOUSEGUARD_MODEL_RESULTS", "runs"), ui, warn=True
    )
    if runs:
        chosen_dataset = "v5_window_15s"
        defaults = next(
            (
                row
                for row in runs
                if row["dataset"] == chosen_dataset and row["split"] == "validation"
            ),
            runs[0],
        )
        variant = experiment(ui, "model-variant", default=defaults["dataset"])
        split = split_control(ui, "model-split", default=defaults["split"])
        recorded_algorithms = [
            name for name in ALGORITHMS if any(row["algorithm"] == name for row in runs)
        ]
        algorithms = (
            st.segmented_control(
                ui.t("Algoritmalar", "Algorithms"),
                recorded_algorithms,
                default=recorded_algorithms,
                selection_mode="multi",
            )
            or []
        )
        comparable = [
            r for r in runs if r["split"] == split and r["algorithm"] in algorithms
        ]
        selected = [r for r in comparable if r["dataset"] == variant]
        if selected:
            rows = [
                {
                    "Algoritma" if ui.lang == "tr" else "Algorithm": r["algorithm"],
                    **{metric_name(ui, k): val for k, val in r["metrics"].items()},
                }
                for r in selected
            ]
            text_table(pd.DataFrame(rows))
        else:
            note(
                ui.t(
                    "Bu filtreler için ölçüm bulunmuyor.",
                    "No measurements match this selection.",
                )
            )
        available = [
            key for key in METRICS if any(key in row["metrics"] for row in comparable)
        ]
        if available:
            st.subheader(
                ui.t("Deney düzenlerine göre ölçüm", "Measurement by experiment")
            )
            metric = st.selectbox(
                ui.t("Ölçüm", "Metric"),
                available,
                format_func=lambda key: metric_name(ui, key),
            )
            chart = go.Figure()
            for algorithm in algorithms:
                values = {
                    r["dataset"]: r["metrics"][metric]
                    for r in comparable
                    if r["algorithm"] == algorithm and metric in r["metrics"]
                }
                if values:
                    chart.add_scatter(
                        x=[ui.name(data.VARIANTS, key) for key in data.VARIANTS],
                        y=[values.get(key) for key in data.VARIANTS],
                        mode="markers+lines",
                        name=algorithm,
                    )
            chart.update_yaxes(title=metric_name(ui, metric))
            st.caption(
                ui.t(
                    "Sabit pencereler süreye göre sıralanır. Tam oturum ve tıklama öncesi düzenler kategorik uçlardır.",
                    "Fixed windows appear in duration order. Full-session and before-click experiments are categorical endpoints.",
                )
            )
            plot(chart, ui)
        with st.expander(ui.t("Özgün model grafikleri", "Original model figures")):
            model_figures(ui)
        matrices = {
            r["algorithm"]: r["confusion"] for r in selected if r.get("confusion")
        }
        if matrices:
            selected_algorithm = st.selectbox(
                ui.t("Hata matrisi algoritması", "Confusion matrix algorithm"),
                tuple(matrices),
            )
            matrix = matrices[selected_algorithm]
            labels = list(map(ui.label, matrix["labels"]))
            chart = go.Figure(
                go.Heatmap(
                    z=matrix["counts"],
                    x=labels,
                    y=labels,
                    colorscale=["#F3E7ED", "#A44365", "#672039"],
                    texttemplate="%{z}",
                )
            )
            chart.update_xaxes(title=ui.t("Tahmin edilen", "Predicted"))
            chart.update_yaxes(title=ui.t("Gerçek", "Actual"), autorange="reversed")
            plot(chart, ui)
    legacy = with_fallback(read_report, ui, warn=True)
    artifact = with_fallback(read_artifact_metadata, ui, warn=True)
    if not runs and not legacy:
        empty(
            ui.t(
                "Henüz doğrulanmış deney sonucu yok.",
                "No verified experiment results yet.",
            ),
            ui.t(
                "Eda’nın sonuç raporu bağlandığında ölçümler ve hata matrisleri görünür.",
                "Measurements and confusion matrices appear when Eda’s report is connected.",
            ),
            "models",
        )
    if legacy:
        with st.expander(
            ui.t("Önceki değerlendirme raporu", "Previous evaluation report")
        ):
            st.text(f"{legacy['model']} · {legacy['version']} · {legacy['split']}")
            text_table(
                pd.DataFrame(
                    [
                        {
                            metric_name(ui, k) if k in METRICS else LEGACY_METRICS[k]: v
                            for k, v in legacy["metrics"].items()
                        }
                    ]
                )
            )
            if matrix := legacy.get("confusion"):
                labels = list(map(ui.label, matrix["labels"]))
                table = pd.DataFrame(matrix["counts"], columns=labels)
                table.insert(0, ui.t("Gerçek sınıf", "Actual class"), labels)
                text_table(table)
    if artifact:
        name, size, digest = artifact
        st.caption(f"{name} · {ui.n(size)} B")
        st.code(digest, language=None)


def optimization(ui):
    heading(ui.name(PAGES, "optimization"), "", compact=True)
    studies = with_fallback(
        lambda: read_results("MOUSEGUARD_OPTUNA_RESULTS", "studies"), ui, warn=True
    )
    if not studies:
        empty(
            ui.t("Henüz Optuna sonucu yok.", "No Optuna results yet."),
            ui.t(
                "Doğrulanmış bir çalışma bağlandığında deneme geçmişi ve kayıtlı parametre önemleri görünür.",
                "Trial history and recorded parameter importances appear when a verified study is connected.",
            ),
            "optimization",
        )
        return
    index = st.selectbox(
        ui.t("Çalışma", "Study"),
        range(len(studies)),
        format_func=lambda i: (
            f"{ui.name(data.VARIANTS, studies[i]['dataset'])} · {studies[i]['algorithm']}"
        ),
    )
    study = studies[index]
    if method := study.get("method"):
        st.caption(
            f"{method} · {len(study['trials'])} {ui.t('deneme', 'trials')} · Validation Macro F1"
        )
    if space := study.get("search_space"):
        with st.expander(ui.t("Arama uzayı", "Search space")):
            text_table(
                pd.DataFrame(
                    [
                        (key, f"{bounds[0]} – {bounds[1]}")
                        for key, bounds in space.items()
                    ],
                    columns=[ui.t("Parametre", "Parameter"), ui.t("Aralık", "Range")],
                )
            )
    trials = sorted(study["trials"], key=lambda r: r["number"])
    select_best = max if study["direction"] == "maximize" else min
    best = select_best(trials, key=lambda r: r["value"])
    score = study["metric"]
    label = metric_name(ui, score) if score in METRICS else score
    history = go.Figure(
        go.Scatter(
            x=[r["number"] for r in trials],
            y=[r["value"] for r in trials],
            mode="markers+lines",
        )
    )
    history.update_xaxes(title=ui.t("Deneme", "Trial"))
    history.update_yaxes(title=label)
    plot(history, ui)
    text_table(
        pd.DataFrame(
            [
                {ui.t("Deneme", "Trial"): r["number"], label: r["value"], **r["params"]}
                for r in trials
            ]
        ).tail(100)
    )
    st.subheader(ui.t("En iyi hiperparametreler", "Best hyperparameters"))
    facts(
        [
            (ui.t("En iyi deneme", "Best trial"), best["number"]),
            (label, f"{best['value']:.5g}"),
        ]
    )
    st.json(best["params"], expanded=True)
    if importance := study.get("parameter_importance"):
        st.subheader(ui.t("Parametre önemleri", "Parameter importance"))
        chart = go.Figure(
            go.Bar(x=list(importance.values()), y=list(importance), orientation="h")
        )
        plot(chart, ui)
    comparisons = [
        {
            ui.t("Aşama", "Stage"): ui.t(*title),
            **{metric_name(ui, k): v for k, v in study[key].items()},
        }
        for key, title in (
            ("before", ("Önce", "Before")),
            ("after", ("Sonra", "After")),
        )
        if key in study
    ]
    if comparisons:
        st.subheader(ui.t("Optimizasyon karşılaştırması", "Optimization comparison"))
        text_table(pd.DataFrame(comparisons))


def live_demo(ui):
    heading(
        ui.t("İnsan mısın, bot mu?", "Human or bot?"),
        ui.t(
            "15 saniye boyunca fareyle hedefleri takip et. Test yalnızca bu alanın içindeki fare hareketlerini kullanır.",
            "Follow the targets with your mouse for 15 seconds. The test only uses mouse movement inside this area.",
        ),
        compact=True,
    )
    slot = "product-demo"
    result_key = "product-demo-result"

    def changed():
        payload = st.session_state.get(slot)
        st.session_state.pop(result_key, None)
        if not isinstance(payload, dict) or payload.get("action") != "predict":
            return
        try:
            features = capture_features(payload.get("points"))
            values = features.iloc[0].to_dict()
            label, probabilities = predict(values)
        except InsufficientMovement:
            st.session_state[result_key] = ("insufficient",)
        except ModelUnavailable as error:
            LOGGER.warning("Live inference is unavailable: %s", error)
            st.session_state[result_key] = ("unavailable",)
        except (ValueError, TypeError, OverflowError):
            LOGGER.warning("Invalid live feature window", exc_info=True)
            st.session_state[result_key] = ("invalid",)
        else:
            st.session_state[result_key] = ("result", label, probabilities, values)

    canvas(
        view="demo",
        key=slot,
        on_change=changed,
        identity=f"demo/{ui.lang}",
        dark=ui.dark,
        lang=ui.lang,
        windowMs=WINDOW_MS,
    )
    result = st.session_state.get(result_key)
    if result:
        status, *details = result
        if status == "result":
            label, probabilities, values = details
            st.subheader(
                ui.t("Model tahmini", "Model prediction") + " · " + ui.label(label)
            )
            levels = []
            for name, value in probabilities.items():
                label_text = escape(ui.label(name))
                percentage = (
                    "&lt;0.01%"
                    if value < 0.00005
                    else "&gt;99.99%"
                    if value >= 0.99995
                    else f"{value:.2%}"
                )
                levels.append(
                    f"<div><dt>{label_text}</dt><dd>{percentage}"
                    f'<meter aria-label="{label_text}" min="0" max="1" value="{value}"></meter></dd></div>'
                )
            st.html('<dl class="demo-probabilities">' + "".join(levels) + "</dl>")
            with st.expander(ui.t("Sekiz hareket özelliği", "Eight movement features")):
                text_table(
                    pd.DataFrame(
                        {
                            ui.t("Özellik", "Feature"): [
                                ui.feature(key) for key in values
                            ],
                            ui.t("Değer", "Value"): list(values.values()),
                        }
                    )
                )
        else:
            messages = {
                "insufficient": ui.t(
                    "Yeterli hareket yok. En az 20 fare hareketi ve iki pozitif zaman farkı gerekiyor.",
                    "Not enough movement. At least 20 mouse moves and two positive time differences are needed.",
                ),
                "invalid": ui.t(
                    "Geçersiz kayıt. Testi yeniden başlat.",
                    "Invalid recording. Restart the test.",
                ),
                "unavailable": ui.t(
                    "Model şu anda kullanılamıyor.",
                    "The model is currently unavailable.",
                ),
            }
            st.warning(messages[status])
    st.caption(
        ui.t(
            "Tarayıcı CSS pikseli kullanır. Eğitimdeki cihaz ölçeği ve kullanım ortamı doğrulanamadı. Olasılıklar model çıktısıdır. Ham hareketler kalıcı olarak saklanmaz.",
            "The browser uses CSS pixels. Training device scale and browsing conditions could not be verified. Probabilities are model outputs. Raw movement is kept only in memory.",
        )
    )


def capture(ui, source):
    live = source == "live"
    heading(ui.name(PAGES, source), "", compact=True)
    st.caption(
        ui.t(
            "Tarayıcıda hareket kaydı ve oynatma."
            if live
            else "Kontrollü sentetik hareket örnekleri.",
            "Browser motion recording and playback."
            if live
            else "Controlled synthetic motion examples.",
        )
    )
    value = canvas(
        view=source,
        identity=f"{source}/{ui.lang}",
        lang=ui.lang,
        dark=ui.dark,
        key=f"capture-{source}",
    )
    state_key = f"recording_{source}"
    if isinstance(value, dict) and value.get("schema") == 1:
        if value.get("action") == "clear":
            st.session_state.pop(state_key, None)
        if value.get("action") == "save" and value.get(
            "request"
        ) != st.session_state.get(f"request_{source}"):
            st.session_state[f"request_{source}"] = value.get("request")
            try:
                st.session_state[state_key] = read_browser_recording(value, source)
            except ValueError:
                st.warning(
                    ui.t(
                        "Kayıt boş veya olay biçimi geçersiz.",
                        "The recording is empty or has an invalid event format.",
                    )
                )
    if state_key in st.session_state:
        st.caption(
            ui.t(
                "Seçilen kayıt yalnızca geçerli oturumun belleğinde.",
                "The selected recording is in this session’s memory.",
            )
        )
        st.button(
            ui.t(
                "Kaydı Yörünge Analizi’nde aç", "Open recording in Trajectory Analysis"
            ),
            on_click=navigate,
            args=("trajectories",),
        )


def about(ui):
    subtitle = ui.t(
        "Makine Öğrenmesi Tabanlı Fare Hareketlerinden İnsan ve Bot Tespiti",
        "Machine learning–based human and bot detection from mouse movements",
    )
    campus = ui.t(
        "İzmir Bakırçay Üniversitesi · Bilgisayar Mühendisliği · 2026",
        "İzmir Bakırçay University · Computer Engineering · 2026",
    )
    workflow_label = ui.t("Araştırma akışı", "Research workflow")
    tech_label = ui.t("Kullanılan teknolojiler", "Technologies in use")
    model_runs = (
        with_fallback(lambda: read_results("MOUSEGUARD_MODEL_RESULTS", "runs"), ui)
        or []
    )
    studies = (
        with_fallback(lambda: read_results("MOUSEGUARD_OPTUNA_RESULTS", "studies"), ui)
        or []
    )
    steps = (
        ("datasets", ui.t("Veri hazırlama", "Data preparation"), True),
        ("segmentation", ui.t("Segmentasyon", "Segmentation"), True),
        ("models", ui.t("Model eğitimi", "Model training"), bool(model_runs)),
        (
            "optimization",
            ui.t("Bayes optimizasyonu", "Bayesian optimization"),
            bool(studies),
        ),
    )
    workflow = "".join(
        f'<li><span class="workflow-icon">{icon(key)}</span><strong>{name}</strong>'
        f"<small>{ui.t('Hazır', 'Ready') if complete else ui.t('Bekliyor', 'Pending')}</small></li>"
        for key, name, complete in steps
    )
    technologies = []
    for mark, name in (
        ("streamlit", "Streamlit"),
        ("pandas", "pandas"),
        ("plotly", "Plotly"),
        ("javascript", "JavaScript Canvas"),
    ):
        svg = HERE / "assets" / f"tech-{mark}.svg"
        artwork = (
            f'<span class="tech-mark" aria-hidden="true" style="--tech:url(data:image/svg+xml;base64,{asset(svg.name)})"></span>'
            if svg.is_file()
            else ""
        )
        technologies.append(f"<li>{artwork}{name}</li>")
    st.html(f"""
        <section class="project-identity">
          <span class="research-mark" aria-hidden="true"></span>
          <h1>MouseGuard <b>ML</b></h1><p>{subtitle}</p><small>{campus}</small>
        </section>
        <ol class="project-workflow" aria-label="{workflow_label}">{workflow}</ol>
        <ul class="project-tech" aria-label="{tech_label}">{"".join(technologies)}</ul>
    """)
    people(ui)
    methodology_section = "en" if ui.lang == "en" else "tr"
    st.html(f"""
      <nav class="project-sources" aria-label="{ui.t("Kaynaklar", "Sources")}">
        <a href="https://m4d.iti.gr/web-bot-detection-dataset/" target="_blank" rel="noopener noreferrer">{ui.t("Veri kaynağı", "Dataset")}</a>
        <a href="https://doi.org/10.1145/3447815" target="_blank" rel="noopener noreferrer">{ui.t("Makale", "Paper")}</a>
        <a href="https://creativecommons.org/licenses/by-nc-sa/2.0/" target="_blank" rel="noopener noreferrer">{ui.t("Lisans", "License")}</a>
        <a href="https://github.com/edakarakocc/MouseGuardML" target="_blank" rel="noopener noreferrer">GitHub</a>
        <a href="https://github.com/edakarakocc/MouseGuardML/blob/feat/streamlit-studio/studio/METHODOLOGY.md#{methodology_section}" target="_blank" rel="noopener noreferrer">{ui.t("Metodoloji", "Methodology")}</a>
      </nav>
    """)


def render_page(ui, page):
    if page != "demo":
        st.session_state.pop("product-demo-result", None)
    base = data.root()
    if page is None:
        summary = with_fallback(lambda: data.summary(base), ui)
        stats = []
        if summary is not None:
            stats = [
                (
                    ui.t("Orijinal oturum", "Original sessions"),
                    int(summary.loc[summary.variant.eq(data.FULL), "sessions"].sum()),
                ),
                (
                    ui.t("Deneysel örnek", "Experimental samples"),
                    int(summary.samples.sum()),
                ),
                (ui.t("Veri seti", "Datasets"), summary.variant.nunique()),
                (ui.t("Hareket özelliği", "Movement features"), len(data.FEATURES)),
            ]
        runs = (
            with_fallback(lambda: read_results("MOUSEGUARD_MODEL_RESULTS", "runs"), ui)
            or []
        )
        final = next(
            (
                row
                for row in runs
                if (
                    row["dataset"] == "v5_window_15s"
                    and row["split"] == "test"
                    and row["algorithm"] == "Gradient Boosting"
                    and "accuracy" in row["metrics"]
                )
            ),
            None,
        )
        st.html(
            landing(ui, stats, icon, final) + f"<script>{HERO_SCRIPT}</script>",
            unsafe_allow_javascript=True,
        )
    elif page == "demo":
        live_demo(ui)
    elif page in ("overview", "datasets", "trajectories", "segmentation"):
        {
            "overview": overview,
            "datasets": datasets,
            "trajectories": trajectories,
            "segmentation": segmentation,
        }[page](ui, base)
    elif page in SOURCES:
        capture(ui, page)
    else:
        {"models": model_page, "optimization": optimization, "about": about}[page](ui)


def main():
    st.set_option("client.showErrorDetails", "none")
    st.set_page_config(
        page_title="MouseGuard ML · Research Studio",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    ui, page = shell()
    try:
        render_page(ui, page)
    except Exception:
        LOGGER.exception("Unexpected error rendering Studio page %s", page or "landing")
        st.error(
            ui.t(
                "Bu ekran yüklenemedi. Sayfayı yenileyip tekrar deneyin.",
                "This page could not load. Refresh and try again.",
            )
        )


if __name__ == "__main__":
    main()
