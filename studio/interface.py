"""Shared language, branding, navigation and display helpers."""

from base64 import b64encode
from dataclasses import dataclass
from functools import lru_cache
from html import escape
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from research import CLASSES, FEATURES

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
STYLE = (HERE / "style.css").read_text(encoding="utf-8")
SHORTCUTS = (HERE / "navigation.js").read_text(encoding="utf-8")
REPO_URL = "https://github.com/edakarakocc/MouseGuardML"
PEOPLE = (
    ("İlhan Kılıç", "ilhanbuilds", "https://ilhanbuilds.github.io/"),
    ("Eda Karakoç", "edakarakocc", None),
)
PAGES = {
    "overview": ("Genel Bakış", "Overview"),
    "datasets": ("Veri Setleri", "Datasets"),
    "trajectories": ("Yörünge Analizi", "Trajectory Analysis"),
    "segmentation": ("Segmentasyon", "Segmentation"),
    "models": ("Model Karşılaştırma", "Model Comparison"),
    "optimization": ("Bayes Optimizasyonu", "Bayesian Optimization"),
    "live": ("Canlı Tespit", "Live Detection"),
    "lab": ("Bot Laboratuvarı", "Bot Lab"),
    "about": ("Proje Hakkında", "About"),
}
FLOW = ("overview", "datasets", "trajectories", "segmentation", "models", "live")

GLYPHS = {
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M19 5l-1.5 1.5m-11 11L5 19"/>',
    "moon": '<path d="M20.9 13.25A9 9 0 0 1 10.75 3.1 9 9 0 1 0 20.9 13.25Z"/>',
    "fullscreen": '<path d="M9 3H3v6m12-6h6v6m0 6v6h-6m-6 0H3v-6"/>',
}


@lru_cache(maxsize=10)
def asset(name):
    return b64encode((ASSETS / name).read_bytes()).decode("ascii")


def glyph_data(name):
    markup = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="18" height="18" '
        'fill="none" stroke="#261D22" stroke-width="1.7" stroke-linecap="round">'
        f"{GLYPHS[name]}</svg>"
    )
    return b64encode(markup.encode()).decode()


@dataclass(frozen=True)
class UI:
    lang: str
    dark: bool
    presenting: bool

    def t(self, tr, en):
        return en if self.lang == "en" else tr

    def name(self, mapping, key):
        return self.t(*mapping[key])

    def label(self, key):
        return self.name(CLASSES, key)

    def feature(self, key):
        return self.name(FEATURES, key)

    def n(self, value):
        return f"{value:,}".replace(",", self.t(".", ","))

    @property
    def colors(self):
        return (
            ("#54C4AA", "#F1BC70", "#E687A8")
            if self.dark
            else ("#18705F", "#975400", "#9D3055")
        )


def navigate(page):
    st.session_state.nav_page = page
    st.query_params["page"] = page


def shell():
    params = st.query_params
    ui = UI(
        "en" if params.get("lang") == "en" else "tr",
        params.get("theme") != "light",
        params.get("present") == "1",
    )
    page = params.get("page", "overview")
    choices = FLOW if ui.presenting else tuple(PAGES)
    if page not in choices:
        page = "overview"

    mode = "dark" if ui.dark else "light"
    lang_button = ui.t("EN", "TR")
    mode_button = "light" if ui.dark else "dark"
    lang_name = ui.t("İngilizce", "Türkçe")
    theme_name = ui.t(
        "Açık tema" if ui.dark else "Koyu tema",
        "Light theme" if ui.dark else "Dark theme",
    )
    present_name = (
        ui.t("Sunumdan çık", "Exit presentation")
        if ui.presenting
        else ui.t("Sunum modu", "Presentation")
    )
    fonts = (
        f'@font-face{{font-family:Manrope;src:url(data:font/woff2;base64,{asset("manrope-latin-wght-normal.woff2")}) format("woff2");'
        "font-weight:200 800;font-display:swap;unicode-range:U+0000-00FF,U+2000-206F}"
        f'@font-face{{font-family:Manrope;src:url(data:font/woff2;base64,{asset("manrope-latin-ext-wght-normal.woff2")}) format("woff2");'
        "font-weight:200 800;font-display:swap;unicode-range:U+0100-024F}"
    )
    symbol = asset(f"symbol-{mode}.svg")
    artwork = (
        f".research-mark{{background-image:url(data:image/svg+xml;base64,{symbol})}}"
        f".theme-icon{{background-image:url(data:image/svg+xml;base64,{glyph_data('sun' if ui.dark else 'moon')})}}"
        f".full-icon{{background-image:url(data:image/svg+xml;base64,{glyph_data('fullscreen')})}}"
    )
    st.html(f"<style>{fonts}{STYLE}{artwork}</style>")
    st.html(
        f'<header class="research-top" data-mode="{mode}" data-language="{ui.lang}" data-present="{int(ui.presenting)}" '
        f'data-favicon="{asset("favicon.svg")}">'
        '<div class="research-brand"><span class="research-mark" aria-hidden="true"></span>'
        f"<div><strong>MouseGuard <b>ML</b></strong><small>{ui.t('Araştırma Stüdyosu', 'Research Studio')} "
        "<span>v0.2.0</span></small></div></div>"
        f'<div class="research-actions"><a href="?lang={lang_button.lower()}&amp;theme={mode}&amp;page={page}&amp;present={int(ui.presenting)}"'
        f' aria-label="{lang_name}">{lang_button}</a>'
        f'<a href="?lang={ui.lang}&amp;theme={mode_button}&amp;page={page}&amp;present={int(ui.presenting)}"'
        f' aria-label="{theme_name}" title="{theme_name}"><span class="utility-icon theme-icon" aria-hidden="true"></span></a>'
        f'<a class="github-link" href="{REPO_URL}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>'
        f'<a href="?lang={ui.lang}&amp;theme={mode}&amp;page={page}&amp;present={int(not ui.presenting)}">{present_name}</a>'
        f'<button type="button" class="full-control" aria-label="{ui.t("Tam ekran", "Fullscreen")}" title="{ui.t("Tam ekran", "Fullscreen")}"><span class="utility-icon full-icon" aria-hidden="true"></span></button>'
        "</div></header>"
        f"<script>{SHORTCUTS}</script>",
        unsafe_allow_javascript=True,
    )
    if ui.presenting:
        with st.container(
            key="present-controls", horizontal=True, vertical_alignment="center"
        ):
            index = FLOW.index(page)
            st.button(
                ui.t("← Önceki", "← Previous"),
                disabled=index == 0,
                on_click=navigate,
                args=(FLOW[index - 1],),
            )
            st.caption(f"{index + 1} / {len(FLOW)} · {ui.name(PAGES, page)}")
            st.button(
                ui.t("Sonraki →", "Next →"),
                disabled=index == len(FLOW) - 1,
                on_click=navigate,
                args=(FLOW[(index + 1) % len(FLOW)],),
            )
    else:
        if st.session_state.get("nav_page") != page:
            st.session_state.nav_page = page
        with st.container(key="research-nav"):
            st.radio(
                ui.t("Sayfalar", "Pages"),
                choices,
                key="nav_page",
                horizontal=True,
                label_visibility="collapsed",
                format_func=lambda key: ui.name(PAGES, key),
                on_change=lambda: navigate(st.session_state.nav_page),
            )
    return ui, page


def heading(title, subtitle):
    st.html(
        f'<div class="research-heading"><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>'
    )


def note(message):
    st.html(f'<p class="research-note">{escape(message)}</p>')


def facts(items):
    content = "".join(
        f"<div><span>{escape(key)}</span><strong>{escape(str(value))}</strong></div>"
        for key, value in items
    )
    st.html(f'<div class="research-facts">{content}</div>')


def people(ui):
    cards = []
    for name, handle, portfolio in PEOPLE:
        wordmark = (
            '<span class="ilhan"><b>/</b>ilhan<b>builds</b></span>'
            if handle == "ilhanbuilds"
            else '<span class="eda">edakarakocc</span>'
        )
        links = f'<a href="https://github.com/{handle}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>'
        if portfolio:
            links += f'<a href="{portfolio}" target="_blank" rel="noopener noreferrer">{ui.t("Portfolyo", "Portfolio")} ↗</a>'
        cards.append(
            f"<article>{wordmark}<strong>{name}</strong><div>{links}</div></article>"
        )
    st.html('<div class="research-people">' + "".join(cards) + "</div>")
    st.caption(
        ui.t(
            "İzmir Bakırçay Üniversitesi · Bilgisayar Mühendisliği · 2026",
            "İzmir Bakırçay University · Computer Engineering · 2026",
        )
    )


def plot(fig, ui, *, height=310):
    fig.update_layout(
        height=height + 45 if ui.presenting else height,
        margin=dict(l=20, r=14, t=14, b=26),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            color="#EEEAF0" if ui.dark else "#231A1D",
            family="Manrope, sans-serif",
            size=16 if ui.presenting else 13,
        ),
        legend=dict(title=None, orientation="h", y=-0.23),
        colorway=ui.colors,
        separators=",." if ui.lang == "tr" else ".,",
    )
    fig.update_xaxes(gridcolor="#39323A" if ui.dark else "#E4DBDF", automargin=True)
    fig.update_yaxes(gridcolor="#39323A" if ui.dark else "#E4DBDF", automargin=True)
    st.plotly_chart(
        fig, theme=None, config={"displayModeBar": False, "locale": ui.lang}
    )


def distribution(frame, ui, *, group=None, count="samples"):
    target = ui.t("Örnek", "Samples")
    colors = dict(zip([ui.label(key) for key in CLASSES], ui.colors))
    data = frame.assign(class_label=frame.label.map(ui.label)).rename(
        columns={count: target}
    )
    fig = px.bar(
        data,
        x=group or "class_label",
        y=target,
        color="class_label",
        color_discrete_map=colors,
        labels={"class_label": ui.t("Sınıf", "Class")},
        category_orders={"class_label": list(colors)},
        barmode="stack",
    )
    fig.update_xaxes(title=None)
    if not group:
        fig.update_layout(showlegend=False)
    plot(fig, ui)


def correlation(frame, ui):
    columns = [ui.feature(c) for c in FEATURES]
    matrix = frame[list(FEATURES)].corr()
    fig = go.Figure(
        go.Heatmap(
            z=matrix.to_numpy(),
            x=columns,
            y=columns,
            colorscale=["#528D88", "#E8DFE2", "#9C2A50"],
            zmin=-1,
            zmax=1,
            colorbar={"title": "r"},
        )
    )
    fig.update_yaxes(autorange="reversed")
    plot(fig, ui, height=465)
