"""MouseGuard ML product pages."""

import logging
from html import escape
from pathlib import Path
from random import choice

import streamlit as st

import research as data
from components import canvas
from demo_ui import live_demo
from design import experiment, split_control
from interface import PAGES, asset, font_css, heading, icon, note, people, shell
from portal import landing
from results import read_results

HERE = Path(__file__).resolve().parent
HERO_SCRIPT = (HERE / "hero.js").read_text(encoding="utf-8")
LOGGER = logging.getLogger("mouseguard.studio")
DATA_ERRORS = (OSError, ValueError, KeyError, TypeError, OverflowError)
# Zero-based rows from the 15-second Test split, selected for two-axis visibility.
PREVIEW_ROWS = {"human": 666, "moderate_bot": 276, "advanced_bot": 469}


def absent_trajectory(ui):
    note(
        ui.t(
            "Olay dosyaları veya doğrulanmış segment bağlantıları bulunamadı. Yörüngeleri açmak için araştırma arşivini bağlayın.",
            "Event files or verified segment links are unavailable. Connect the research archive to view trajectories.",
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


def trajectory_features(ui, features, selected):
    cells = "".join(
        "<tr>"
        f'<th scope="row">{escape(ui.feature(feature))}</th>'
        + "".join(
            f"<td>{features.at[index, feature]:.5g}</td>" for index in selected.values()
        )
        + "</tr>"
        for feature in data.FEATURES
    )
    classes = "".join(
        f'<th scope="col" data-label="{label}">{escape(ui.label(label))}</th>'
        for label in selected
    )
    st.html(
        '<div class="research-table trace-features"><table>'
        f"<caption>{ui.t('Hareket özellikleri', 'Movement features')}</caption>"
        f'<thead><tr><th scope="col">{ui.t("Özellik", "Feature")}</th>{classes}</tr></thead>'
        f"<tbody>{cells}</tbody></table></div>"
    )


def trajectories(ui, base):
    heading(ui.name(PAGES, "trajectories"), "", compact=True)
    with st.container(key="experiment-controls", horizontal=True):
        variant = experiment(ui, "trace-variant", default=data.MODEL_VARIANT)
        split = split_control(ui, "trace-split", default="test")
        available = (base / "datasets/events").is_dir()
        rows = (
            with_fallback(lambda: data.linked(base, variant, split), ui)
            if available
            else None
        )
        randomize = st.button(
            ui.t("Rastgele örnek", "Random sample"), disabled=rows is None or rows.empty
        )
    if rows is None or rows.empty:
        absent_trajectory(ui)
        return

    slot = "trajectory-workbench"
    options = {
        label: rows.index[rows.label.eq(label)].tolist() for label in data.CLASSES
    }
    payloads, selected = [], {}
    for label, candidates in options.items():
        if not candidates:
            continue
        key = f"trace-{variant}-{split}-{label}"
        current = st.session_state.get(key)
        if current not in candidates:
            preview = PREVIEW_ROWS[label]
            current = (
                preview
                if (variant, split) == (data.MODEL_VARIANT, "test")
                and preview in candidates
                else candidates[0]
            )
        if randomize and len(candidates) > 1:
            current = choice([index for index in candidates if index != current])
            st.session_state[key] = current
        trace = with_fallback(
            lambda current=current, label=label: data.trace_for(
                base, rows.loc[current], ui.label(label), variant=variant
            ),
            ui,
            warn=True,
        )
        if trace:
            payloads.append(
                dict(trace.component_data(), options=candidates, selected=current)
            )
            selected[label] = current
    if not payloads:
        absent_trajectory(ui)
        return
    identity = repr((variant, split, ui.lang, list(selected.values())))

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
        fonts=font_css(),
        on_change=changed,
    )
    trajectory_features(ui, data.features(base, variant, split)[0], selected)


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
        ("", "scikit-learn"),
        ("javascript", "JavaScript Canvas"),
    ):
        svg = HERE / "assets" / f"tech-{mark}.svg"
        artwork = (
            f'<span class="tech-mark" aria-hidden="true" style="--tech:url(data:image/svg+xml;base64,{asset(svg.name)})"></span>'
            if mark and svg.is_file()
            else ""
        )
        technologies.append(f"<li>{artwork}{name}</li>")
    st.html(f"""
        <section class="project-identity">
          <span class="research-mark" aria-hidden="true"></span>
          <h1>MouseGuard <b>ML</b></h1><p>{subtitle}</p><small>{campus} · v0.7.1</small>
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


def home(ui, base):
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
                row["dataset"] == data.MODEL_VARIANT
                and row["split"] == "test"
                and row["algorithm"] == "Gradient Boosting"
                and {"accuracy", "macro_f1"} <= row["metrics"].keys()
            )
        ),
        None,
    )
    st.html(
        landing(ui, stats, icon, final) + f"<script>{HERO_SCRIPT}</script>",
        unsafe_allow_javascript=True,
    )


def main():
    st.set_option("client.showErrorDetails", "none")
    st.set_page_config(
        page_title="MouseGuard ML",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    ui, page = shell()
    base = data.root()
    pages = {
        None: lambda: home(ui, base),
        "demo": lambda: live_demo(ui, base),
        "trajectories": lambda: trajectories(ui, base),
        "about": lambda: about(ui),
    }
    try:
        pages[page]()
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
