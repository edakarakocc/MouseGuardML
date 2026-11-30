"""MouseGuard ML Research Studio."""

from dataclasses import replace
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit.components.v1 import declare_component

import research as data
from archive import map_sessions, parse_trace, phase1_root, raw_path, read_raw
from data import read_features
from interface import (
    PAGES,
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
canvas = declare_component("mouseguard_canvas", path=str(HERE / "component"))
DATA_ERRORS = (OSError, ValueError, KeyError, TypeError, OverflowError)
SOURCES = ("live", "lab")


def select(mapping, name, ui, key, *, index=0):
    return st.selectbox(
        name,
        tuple(mapping),
        index=index,
        key=key,
        format_func=lambda value: ui.name(mapping, value),
    )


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
        if warn:
            st.warning(
                ui.t(
                    "Araştırma dosyaları okunamadı veya doğrulanamadı.",
                    "The research files could not be read or verified.",
                )
            )
        return None


def representative(base, variant, split, phase, ui):
    rows = data.compare_rows(base, variant, split, phase)
    if rows is None:
        return []
    samples = rows.groupby("label", sort=False).head(1).set_index("label", drop=False)
    return [
        data.trace_for(base, samples.loc[label], ui.label(label), variant=variant)
        for label in data.CLASSES
        if label in samples.index
    ]


def overview(ui, base):
    heading(
        ui.t("Fare hareketinden davranışa", "From mouse movement to behaviour"),
        ui.t(
            "İnsan ve bot oturumlarını karşılaştırın. Aynı fare kaydından üretilen zaman pencerelerinin araştırmayı nasıl değiştirdiğini inceleyin.",
            "Compare human and automated sessions. Explore how time windows from the same mouse recording shape the experiment.",
        ),
    )
    summary = with_fallback(lambda: data.summary(base), ui, warn=True)
    if summary is not None:
        totals = summary.loc[summary.variant.eq(data.FULL)]
        facts(
            [
                (
                    ui.t("Kabul edilen oturum", "Accepted sessions"),
                    ui.n(int(totals.sessions.sum())),
                ),
                (
                    ui.t("Deneysel veri seti", "Experimental datasets"),
                    summary.variant.nunique(),
                ),
                (
                    ui.t("Deneysel örnek", "Experimental samples"),
                    ui.n(int(summary.samples.sum())),
                ),
                (ui.t("Hareket özelliği", "Movement features"), len(data.FEATURES)),
                (ui.t("Sınıf", "Classes"), len(data.CLASSES)),
            ]
        )
        st.caption(
            ui.t(
                "Deneysel örnek sayısı farklı deneylerdeki satırları toplar. Bir oturum birden fazla örnek üretebilir.",
                "The experimental count sums rows across datasets. A session can produce multiple samples.",
            )
        )
        split_counts = summary.groupby("split").samples.sum()
        facts(
            [
                (ui.name(data.SPLITS, split), ui.n(int(split_counts[split])))
                for split in data.SPLITS
            ]
        )
    left, right = st.columns(2)
    left.button(
        ui.t("Veri setlerini keşfet", "Explore datasets"),
        type="primary",
        on_click=navigate,
        args=("datasets",),
    )
    right.button(
        ui.t("Canlı testi aç", "Open live test"), on_click=navigate, args=("live",)
    )
    st.subheader(ui.t("Gerçek yörüngeler", "Recorded trajectories"))
    traces = with_fallback(
        lambda: representative(base, data.SHORT, "train", "phase2", ui), ui
    )
    if traces:
        st.caption(
            ui.t(
                "Phase 2 · 5 saniyelik eğitim segmentleri · Her sınıftan bir kayıt",
                "Phase 2 · Five-second training segments · One recording per class",
            )
        )
        show_traces(traces, ui, "overview-preview", compact=True)
    else:
        absent_trajectory(ui)
    if not ui.presenting:
        st.subheader(ui.t("Geliştiriciler", "Developers"))
        people(ui)


def columns_for(ui, frame):
    return frame.assign(label=frame.label.map(ui.label)).rename(
        columns={
            "label": ui.t("Sınıf", "Class"),
            **{key: ui.feature(key) for key in data.FEATURES},
        }
    )


def inspect_row(variant, split, phase, label, index):
    st.session_state.requested_trace = (variant, split, phase, label, index)
    navigate("trajectories")


def datasets(ui, base):
    heading(
        ui.name(PAGES, "datasets"),
        ui.t(
            "Yedi deneyin ortak sekiz hareket özelliğini inceleyin.",
            "Explore the eight movement features shared by the seven experiments.",
        ),
    )
    left, right = st.columns(2)
    with left:
        variant = select(
            data.VARIANTS, ui.t("Deney", "Experiment"), ui, "dataset-variant", index=2
        )
    with right:
        split = select(
            data.SPLITS, ui.t("Veri ayrımı", "Data split"), ui, "dataset-split"
        )
    result = with_fallback(lambda: data.features(base, variant, split), ui, warn=True)
    if result is None:
        return
    features, _ = result
    if variant == data.CLICK:
        note(
            ui.t(
                "Tıklama öncesi deney yalnız Phase 2 örneklerini içerir.",
                "The before-click experiment contains Phase 2 samples only.",
            )
        )
    labels = st.multiselect(
        ui.t("Sınıflar", "Classes"),
        tuple(data.CLASSES),
        default=list(data.CLASSES),
        format_func=ui.label,
    )
    query = (
        st.text_input(
            ui.t(
                "Sınıf, sıra veya özellik değeri ara",
                "Search class, row, or feature value",
            )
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
    st.caption(
        ui.t(
            f"{ui.n(len(subset))} / {ui.n(len(features))} sonuç",
            f"{ui.n(len(subset))} / {ui.n(len(features))} results",
        )
    )
    if subset.empty:
        note(
            ui.t("Filtrelere uyan örnek bulunamadı.", "No samples match these filters.")
        )
        return
    table_tab, distribution_tab, correlation_tab, legacy_tab = st.tabs(
        [
            ui.t("Özellik tablosu", "Feature table"),
            ui.t("Dağılımlar", "Distributions"),
            ui.t("Korelasyon", "Correlation"),
            ui.t("Özgün Faz 1", "Original Phase 1"),
        ]
    )
    with table_tab:
        total_pages = (len(subset) + 29) // 30
        page = st.number_input(
            ui.t("Tablo sayfası", "Table page"),
            min_value=1,
            max_value=total_pages,
            value=1,
            key=f"dataset-page-{variant}-{split}-{len(subset)}",
        )
        batch = columns_for(ui, subset.iloc[(page - 1) * 30 : page * 30])
        batch.insert(0, "#", batch.index + 1)
        text_table(batch)
        links = with_fallback(lambda: data.linked(base, variant, split), ui)
        if links is not None:
            index = st.selectbox(
                ui.t("İncelenecek CSV satırı", "CSV row to inspect"),
                batch.index,
                format_func=lambda i: f"#{i + 1}",
                key=f"dataset-trace-{variant}-{split}-{page}-{len(subset)}",
            )
            row = links.loc[index]
            st.button(
                ui.t("Satırın yörüngesini aç", "Open row trajectory"),
                on_click=inspect_row,
                args=(variant, split, row.source_phase, row.label, index),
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
        for label, color in zip(data.CLASSES, ui.colors):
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
    with legacy_tab:
        st.caption(
            ui.t(
                "Eda’nın özgün on özellikli Faz 1 çalışması · ayrı eğitim ve test bölümleri.",
                "Eda’s original ten-feature Phase 1 work · separate training and test splits.",
            )
        )
        if st.checkbox(ui.t("Özgün tabloyu göster", "Show original table")):
            legacy = with_fallback(read_features, ui, warn=True)
            if legacy is not None:
                original_split = st.selectbox(
                    ui.t("Özgün ayrım", "Original split"),
                    ("Train", "Test"),
                    format_func=lambda s: ui.name(data.SPLITS, s.lower()),
                )
                displayed = columns_for(
                    ui,
                    legacy.loc[legacy.split.eq(original_split)].drop(columns="split"),
                )
                displayed = displayed.rename(
                    columns={
                        "row": "#",
                        "left_click_counts": ui.t("Sol tıklama", "Left clicks"),
                        "right_click_counts": ui.t("Sağ tıklama", "Right clicks"),
                    }
                )
                text_table(displayed)


def legacy_trajectory(ui):
    if not st.checkbox(
        ui.t("Özgün Faz 1 yörüngesini aç", "Open original Phase 1 trajectory")
    ):
        return
    root = phase1_root()
    frame = with_fallback(read_features, ui)
    mapping = (
        with_fallback(lambda: map_sessions(root, frame), ui)
        if root.is_dir() and frame is not None
        else None
    )
    if not mapping:
        absent_trajectory(ui)
        return
    split, row = st.selectbox(
        ui.t("Özgün CSV sırası", "Original CSV row"),
        list(mapping),
        format_func=lambda key: f"{ui.name(data.SPLITS, key[0].lower())} · #{key[1]}",
    )
    session, group = mapping[(split, row)]
    label = frame.loc[frame.split.eq(split) & frame.row.eq(row), "label"].iloc[0]
    visual = with_fallback(
        lambda: parse_trace(
            read_raw(raw_path(root, group, session), session), ui.label(label)
        ),
        ui,
        warn=True,
    )
    if visual:
        st.caption(
            ui.t(
                "Özgün oynatıcı kaynak zaman birimini ve yaklaşık tıklama konumlarını gösterir.",
                "The original player displays source time units and approximate click positions.",
            )
        )
        show_traces(
            [replace(visual[0], unit=ui.t("kaynak birimi", "source unit"))],
            ui,
            f"legacy-{split}-{row}",
        )


def trajectories(ui, base):
    heading(
        ui.name(PAGES, "trajectories"),
        ui.t(
            "Üç sınıfı aynı zaman ekseninde oynatın ve hareket yoğunluğunu inceleyin.",
            "Play three classes on the same timeline and inspect movement density.",
        ),
    )
    request = st.session_state.pop("requested_trace", None)
    if request:
        experiment, partition, origin, label, index = request
        st.session_state["trace-variant"] = experiment
        st.session_state["trace-split"] = partition
        st.session_state[f"trace-phase-{experiment}"] = origin
        st.session_state[f"trace-{experiment}-{partition}-{origin}-{label}"] = index
    cols = st.columns(3)
    with cols[0]:
        variant = select(
            data.VARIANTS, ui.t("Deney", "Experiment"), ui, "trace-variant", index=2
        )
    with cols[1]:
        split = select(
            data.SPLITS, ui.t("Veri ayrımı", "Data split"), ui, "trace-split"
        )
    with cols[2]:
        phases = {"phase2": ("Phase 2", "Phase 2")}
        if variant != data.CLICK:
            phases["phase1"] = ("Phase 1", "Phase 1")
        phase = select(
            phases, ui.t("Veri fazı", "Data phase"), ui, f"trace-phase-{variant}"
        )
    rows = with_fallback(lambda: data.compare_rows(base, variant, split, phase), ui)
    traces, feature_rows, keys = [], [], []
    if rows is None:
        absent_trajectory(ui)
    else:
        features = data.features(base, variant, split)[0]
        slots = st.columns(3)
        for idx, label in enumerate(data.CLASSES):
            options = rows.loc[rows.label.eq(label), "feature_row"].tolist()
            with slots[idx]:
                if not options:
                    st.caption(
                        ui.t(
                            f"{ui.label(label)} için kayıt yok.",
                            f"No recording for {ui.label(label)}.",
                        )
                    )
                    continue
                index = st.selectbox(
                    ui.label(label),
                    options,
                    format_func=lambda n: f"#{n + 1}",
                    key=f"trace-{variant}-{split}-{phase}-{label}",
                )
            row = rows.loc[index]
            trace = with_fallback(
                lambda: data.trace_for(base, row, ui.label(label), variant=variant),
                ui,
                warn=True,
            )
            if trace:
                traces.append(trace)
                feature_rows.append(features.iloc[index])
                keys.append(str(index))
        if traces:
            st.caption(
                ui.t(
                    "Geometriler aynı koordinat birimiyle çizilir ve görünüm ortak ölçek kullanır. Hız, koordinat birimi/ms cinsindendir. Tıklama işareti için kayıtlı konum ve zaman gerekir.",
                    "Geometry uses source coordinates and a common display scale. Speed is in coordinate units/ms. Click markers require a recorded position and time.",
                )
            )
            show_traces(
                traces, ui, f"compare-{variant}-{split}-{phase}-{'-'.join(keys)}"
            )
            with st.expander(
                ui.t("Seçilen kayıtların özellikleri", "Selected recording features"),
                expanded=True,
            ):
                text_table(columns_for(ui, pd.DataFrame(feature_rows)))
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
    if not ui.presenting:
        with st.expander(ui.t("Özgün Faz 1 oynatıcı", "Original Phase 1 player")):
            legacy_trajectory(ui)


def window_figure(origin, full, accepted, rejected, current, ui):
    fig = go.Figure()
    for frame, name, ink, height in [
        (accepted, ui.t("Kabul", "Accepted"), ui.colors[0], 1),
        (rejected, ui.t("Elenen", "Rejected"), ui.colors[2], 0.4),
    ]:
        xs, ys = [], []
        for left, right in (
            frame[["start_ms", "end_ms"]].dropna().itertuples(index=False, name=None)
        ):
            xs += [(left - origin) / 1000, (right - origin) / 1000, None]
            ys += [height, height, None]
        fig.add_scatter(
            x=xs, y=ys, mode="lines", name=name, line=dict(color=ink, width=8)
        )
    fig.update_xaxes(
        title=ui.t("Oturum başlangıcından itibaren (s)", "Seconds from session start"),
        range=[0, (full.end_ms - origin) / 1000],
    )
    fig.update_yaxes(showticklabels=False, range=[0, 1.35])
    if current is not None:
        fig.add_vrect(
            x0=(current.start_ms - origin) / 1000,
            x1=(current.end_ms - origin) / 1000,
            fillcolor=ui.colors[1],
            opacity=0.24,
            line_color=ui.colors[1],
        )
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
    heading(
        ui.name(PAGES, "segmentation"),
        ui.t(
            "Bir oturumun zaman pencerelerini, kabul edilen parçaları ve dışlama nedenlerini izleyin.",
            "Follow time windows, accepted segments, and rejection reasons for a recorded session.",
        ),
    )
    st.caption(
        ui.t(
            "Tıklama öncesi deney yalnız Phase 2 içerir.",
            "The before-click experiment contains Phase 2 only.",
        )
    )
    summary = with_fallback(lambda: data.summary(base), ui, warn=True)
    if summary is not None:
        totals = summary.groupby("variant").samples.sum().reindex(data.VARIANTS)
        st.subheader(ui.t("Deney başına örnek sayısı", "Sample count by experiment"))
        fig = go.Figure(
            go.Bar(
                x=[ui.name(data.VARIANTS, v) for v in totals.index],
                y=totals,
                marker_color=ui.colors[2],
            )
        )
        fig.update_yaxes(title=ui.t("Örnek", "Samples"))
        plot(fig, ui, height=275)
    left, right = st.columns(2)
    with left:
        split = select(
            data.SPLITS, ui.t("Veri ayrımı", "Data split"), ui, "segment-split"
        )
    with right:
        widths = {k: data.VARIANTS[k] for k in data.WINDOWS}
        variant = select(
            widths,
            ui.t("Pencere süresi", "Window duration"),
            ui,
            "segment-width",
            index=1,
        )
    if summary is not None:
        st.subheader(ui.t("Sınıf dağılımı", "Class distribution"))
        mix = summary.loc[
            summary.variant.eq(variant) & summary.split.eq(split), list(data.CLASSES)
        ].iloc[0]
        distribution(mix.rename("samples").rename_axis("label").reset_index(), ui)
    full_rows = with_fallback(lambda: data.linked(base, data.FULL, split), ui)
    all_windows = with_fallback(lambda: data.linked(base, variant, split), ui)
    rejected = with_fallback(lambda: data.rejections(base), ui)
    if full_rows is None or all_windows is None or rejected is None:
        absent_trajectory(ui)
        return
    index = st.selectbox(
        ui.t("Gerçek oturum", "Recorded session"),
        full_rows.index,
        format_func=lambda n: (
            f"{ui.label(full_rows.loc[n, 'label'])} · {full_rows.loc[n, 'source_phase']} · #{n + 1}"
        ),
        key=f"segment-session-{split}",
    )
    full = full_rows.loc[index]
    selected = all_windows.loc[all_windows.session_id.eq(full.session_id)]
    dropped = rejected.loc[
        rejected.session_id.eq(full.session_id) & rejected.variant.eq(variant)
    ]
    facts(
        [
            (ui.t("Oturum", "Session"), 1),
            (ui.t("Kabul edilen pencere", "Accepted windows"), len(selected)),
            (ui.t("Elenen pencere", "Rejected windows"), len(dropped)),
        ]
    )
    sample = None
    if not selected.empty:
        sample = st.selectbox(
            ui.t("Kabul edilen segment", "Accepted segment"),
            selected.index,
            format_func=lambda n: (
                f"#{n + 1} · {(selected.loc[n, 'start_ms'] - full.start_ms) / 1000:g} s"
            ),
            key=f"segment-row-{split}-{index}-{variant}",
        )
    current = selected.loc[sample] if sample is not None else None
    plot(
        window_figure(full.start_ms, full, selected, dropped, current, ui),
        ui,
        height=180,
    )
    if not dropped.empty:
        counts = (
            dropped.reason.value_counts()
            .rename_axis(ui.t("Dışlama nedeni", "Rejection reason"))
            .reset_index(name=ui.t("Pencere", "Windows"))
        )
        counts.iloc[:, 0] = counts.iloc[:, 0].map(
            lambda reason: ui.name(REASONS, reason) if reason in REASONS else reason
        )
        text_table(counts)
    original = with_fallback(
        lambda: data.trace_for(
            base, full, ui.t("Özgün yörünge", "Original trajectory")
        ),
        ui,
        warn=True,
    )
    if current is None:
        note(
            ui.t(
                "Bu oturumda seçilen sürede kabul edilmiş pencere yok.",
                "This session has no accepted windows at this duration.",
            )
        )
        show_traces(
            [original] if original else [],
            ui,
            f"seg-full-{split}-{index}",
            compact=True,
        )
        return
    segment = with_fallback(
        lambda: data.trace_for(
            base,
            current,
            ui.t("Seçilen pencere", "Selected window"),
            variant=variant,
        ),
        ui,
        warn=True,
    )
    show_traces(
        [item for item in (original, segment) if item],
        ui,
        f"segment-{variant}-{split}-{index}-{sample}",
        compact=True,
    )
    text_table(columns_for(ui, data.features(base, variant, split)[0].iloc[[sample]]))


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


def model_page(ui):
    heading(
        ui.name(PAGES, "models"),
        ui.t(
            "Eda’nın sonuç dosyalarındaki ölçümleri veri seti ve algoritmaya göre karşılaştırın.",
            "Compare measurements from Eda’s reports by dataset and algorithm.",
        ),
    )
    runs = with_fallback(
        lambda: read_results("MOUSEGUARD_MODEL_RESULTS", "runs"), ui, warn=True
    )
    if runs:
        variant = select(
            data.VARIANTS, ui.t("Deney", "Experiment"), ui, "model-variant"
        )
        split = select(
            data.SPLITS,
            ui.t("Değerlendirme ayrımı", "Evaluation split"),
            ui,
            "model-split",
            index=2,
        )
        algorithms = st.multiselect(
            ui.t("Algoritmalar", "Algorithms"), ALGORITHMS, default=list(ALGORITHMS)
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
        note(
            ui.t(
                "Henüz doğrulanmış deney sonucu yok. Sonuç dosyası bağlandığında ölçümler ve hata matrisleri burada görünür.",
                "No verified experiment results yet. Connect a report to display measurements and confusion matrices.",
            )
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
    heading(
        ui.name(PAGES, "optimization"),
        ui.t(
            "Önceden tamamlanan Optuna denemelerini ve parametre önemlerini inceleyin.",
            "Inspect completed Optuna trials and parameter importances.",
        ),
    )
    studies = with_fallback(
        lambda: read_results("MOUSEGUARD_OPTUNA_RESULTS", "studies"), ui, warn=True
    )
    if not studies:
        note(
            ui.t(
                "Henüz Optuna sonucu yok. Sonuç dosyası bağlandığında denemeler burada görünür.",
                "No Optuna results yet. Trials appear when a result file is connected.",
            )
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


def capture(ui, source):
    live = source == "live"
    heading(
        ui.name(PAGES, source),
        ui.t(
            "İşaretli alandaki dört hedefe veya doğrulama kutusuna fareyle ilerleyin."
            if live
            else "Doğrudan tıklama, sabit hızlı doğru ve köşeli test rotasını karşılaştırın.",
            "Use your mouse to reach four targets or the verification checkbox inside the test area."
            if live
            else "Compare a direct click, a constant-speed line, and a fixed path with corners.",
        ),
    )
    if live:
        note(
            ui.t(
                "Canlı tahmin için doğrulanmış model bağlantısı bekleniyor. Kayıt tarayıcı belleğinde başlar.",
                "Live predictions require a verified model integration. Recording starts in browser memory.",
            )
        )
    else:
        note(
            ui.t(
                "Sentetik senaryolar bu stüdyonun Canvas oynatıcısında çalışır. Çizgi sabit adım ve zaman farkı, köşeli rota yön değişimi, doğrudan tıklama ise hareketsiz etkileşim örneğidir.",
                "Synthetic scenarios run inside this studio’s Canvas player. The line uses fixed steps and intervals, the cornered route changes direction, and the direct click has no movement.",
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
    heading(
        ui.name(PAGES, "about"),
        ui.t(
            "İki fazlı fare davranışı araştırması ve deneylerin sınırları.",
            "A two-phase study of mouse behaviour and its experimental limits.",
        ),
    )
    st.subheader(ui.t("Akademik yöntem", "Research method"))
    st.write(
        ui.t(
            "MouseGuard ML, insan, orta düzey bot ve gelişmiş bot sınıflarında fare hareketini inceler. Oturumlar segmentasyondan önce gruplarına göre ayrılır. Yedi deney aynı sekiz hareket özelliğini Eda’nın özgün hesaplama hücrelerinden alır.",
            "MouseGuard ML studies mouse movement in human, moderate-bot, and advanced-bot sessions. Groups are assigned to splits before segmentation. All seven experiments derive the same eight movement features from Eda’s original calculation cells.",
        )
    )
    st.subheader(ui.t("Araştırma sınırlamaları", "Research limitations"))
    st.write(
        ui.t(
            "Katılımcı kimlikleri doğrulanamadığı için kişi düzeyinde bağımsızlık bilinmiyor. Sınıf dağılımları ve bir oturumun ürettiği pencere sayısı değişken. Phase 1 tıklamalarının saati eksik. Koordinatlar özgün ekran biriminde korunuyor.",
            "Participant-level independence is unknown because identities could not be verified. Class distributions and window counts per session vary. Phase 1 clicks lack timestamps. Coordinates retain their original screen units.",
        )
    )
    st.subheader(ui.t("Veri kaynağı ve teknoloji", "Data source and technology"))
    st.write(
        ui.t(
            "Iliou ve arkadaşları (2021) · Web Bot Detection Dataset · CC BY-NC-SA 2.0. Studio, Streamlit, pandas, Plotly ve JavaScript Canvas kullanır.",
            "Iliou et al. (2021) · Web Bot Detection Dataset · CC BY-NC-SA 2.0. Studio uses Streamlit, pandas, Plotly, and JavaScript Canvas.",
        )
    )
    st.markdown(
        ui.t(
            "[Veri seti](https://m4d.iti.gr/web-bot-detection-dataset/) · [Makale](https://doi.org/10.1145/3447815) · [Lisans](https://creativecommons.org/licenses/by-nc-sa/2.0/)",
            "[Dataset](https://m4d.iti.gr/web-bot-detection-dataset/) · [Paper](https://doi.org/10.1145/3447815) · [License](https://creativecommons.org/licenses/by-nc-sa/2.0/)",
        )
    )
    st.subheader(ui.t("Geliştiriciler", "Developers"))
    people(ui)


def main():
    st.set_page_config(
        page_title="MouseGuard ML · Research Studio",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    ui, page = shell()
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
        st.html(
            landing(ui, stats, icon) + f"<script>{HERO_SCRIPT}</script>",
            unsafe_allow_javascript=True,
        )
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


if __name__ == "__main__":
    main()
