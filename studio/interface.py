"""Shared language, branding, navigation and display helpers."""

from base64 import b64encode
from dataclasses import dataclass
from functools import lru_cache
from html import escape
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from portal import PEOPLE, address, sidebar, wordmark
from research import CLASSES, FEATURES

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
STYLE = (HERE / "style.css").read_text(encoding="utf-8")
PORTAL_STYLE = (HERE / "portal.css").read_text(encoding="utf-8")
SHORTCUTS = (HERE / "navigation.js").read_text(encoding="utf-8")
REPO_URL = "https://github.com/edakarakocc/MouseGuardML"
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
    "menu": '<rect x="3" y="4.5" width="18" height="15" rx="2"/><path d="M9 5v14"/>',
    "arrow": '<path d="M5 12h14m-6-6 6 6-6 6"/>',
    "play": '<path d="M7 4.5v15l12-7.5L7 4.5Z"/>',
    "cursor": '<path d="m5 3 15 11-7 1-2 6L5 3Z"/>',
    "overview": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18m-10 0v10"/>',
    "datasets": '<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v13c0 4 16 4 16 0v-13M4 12c0 4 16 4 16 0"/>',
    "trajectories": '<path d="M3 18c4-1 3-9 7-8s4 9 7 5 1-9 4-10"/>',
    "segmentation": '<path d="M3 7h18M3 17h18M8 5v14m8-14v14"/>',
    "models": '<path d="M4 20V4m0 16h16M9 16v-4m5 4V7m5 9v-7"/>',
    "optimization": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".5"/>',
    "live": '<path d="M3 12h4l2-6 4 12 2-6h6"/>',
    "lab": '<path d="M9 3h6m-5 0v7l-5 8a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-8V3M8 15h8"/>',
    "about": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/>',
    "github": '<path d="M8 20c-4 1-4-2-6-2m12 4v-3.9a3.4 3.4 0 0 0-1-2.7c3.4-.4 6.8-1.7 6.8-7.3a5.6 5.6 0 0 0-1.5-3.9c.2-.4.7-1.9-.1-3.8 0 0-1.2-.4-4 1.5a15.4 15.4 0 0 0-7.2 0c-2.8-1.9-4-1.5-4-1.5-.8 1.9-.3 3.4-.1 3.8A5.6 5.6 0 0 0 1.4 8c0 5.5 3.4 6.9 6.8 7.3a3.4 3.4 0 0 0-1 2.7V22" transform="translate(2 1) scale(.9)"/>',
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


def icon(name):
    return f'<span class="mg-icon mg-icon-{name}" aria-hidden="true"></span>'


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
    requested = params.get("page")
    ui = UI(
        "en" if params.get("lang") == "en" else "tr",
        params.get("theme") != "light",
        requested is not None and params.get("present") == "1",
    )
    choices = FLOW if ui.presenting else tuple(PAGES)
    page = requested if requested in choices or requested is None else "overview"
    mode = "dark" if ui.dark else "light"
    lang_button = ui.t("EN", "TR")
    mode_button = "light" if ui.dark else "dark"
    theme_label = (
        ui.t("Açık tema", "Light theme") if ui.dark else ui.t("Koyu tema", "Dark theme")
    )
    fonts = (
        f'@font-face{{font-family:Manrope;src:url(data:font/woff2;base64,{asset("manrope-latin-wght-normal.woff2")}) format("woff2");'
        "font-weight:200 800;font-display:swap;unicode-range:U+0000-00FF,U+2000-206F}"
        f'@font-face{{font-family:Manrope;src:url(data:font/woff2;base64,{asset("manrope-latin-ext-wght-normal.woff2")}) format("woff2");'
        "font-weight:200 800;font-display:swap;unicode-range:U+0100-024F}"
    )
    artwork = f".research-mark{{background-image:url(data:image/svg+xml;base64,{asset(f'symbol-{mode}.svg')})}}"
    artwork += "".join(
        f".mg-icon-{name}{{--mg-icon:url(data:image/svg+xml;base64,{glyph_data(name)})}}"
        for name in GLYPHS
    )
    st.html(f"<style>{fonts}{STYLE}{PORTAL_STYLE}{artwork}</style>")
    brand = (
        f'<a class="research-brand" href="{address(ui)}" aria-label="MouseGuard ML">'
        '<span class="research-mark" aria-hidden="true"></span><strong>MouseGuard <b>ML</b></strong></a>'
    )
    collapse_label = ui.t("Kenar menüyü değiştir", "Toggle sidebar")
    menu = (
        f'<button type="button" class="mg-icon-button mg-menu-control" aria-controls="mg-sidebar" '
        f'aria-expanded="false" aria-label="{collapse_label}" title="{collapse_label}">{icon("menu")}</button>'
        if page and not ui.presenting
        else ""
    )
    context = (
        f'<span class="mg-crumb"><span>{ui.t("Stüdyo", "Studio")}</span><span aria-hidden="true">/</span>{ui.name(PAGES, page)}</span>'
        if page and not ui.presenting
        else brand
    )
    present_label = (
        ui.t("Sunumdan çık", "Exit presentation")
        if ui.presenting
        else ui.t("Sunum modu", "Presentation")
    )
    full_label = ui.t("Tam ekran", "Fullscreen")
    action = (
        f'<a class="mg-button mg-primary mg-enter" href="{address(ui, "overview")}">'
        f"{ui.t('Stüdyoya giriş', 'Enter studio')}{icon('arrow')}</a>"
        if page is None
        else f'<a class="mg-button mg-tertiary" href="{address(ui, page, present=not ui.presenting)}">{present_label}</a>'
        f'<button class="mg-icon-button full-control" type="button" aria-label="{full_label}" title="{full_label}">{icon("fullscreen")}</button>'
    )
    section = (
        "landing" if page is None else "presentation" if ui.presenting else "studio"
    )
    content = (
        f'<header class="research-top" data-mode="{mode}" data-language="{ui.lang}" data-present="{int(ui.presenting)}" '
        f'data-section="{section}" data-favicon="{asset("favicon.svg")}">'
        f'<div class="mg-top-inner"><div class="mg-top-start">{menu}{context}</div><nav class="research-actions" '
        f'aria-label="{ui.t("Uygulama seçenekleri", "App controls")}">'
        f'<a class="mg-icon-button mg-language" href="{address(ui, page, lang=lang_button.lower(), present=ui.presenting)}" '
        f'aria-label="{ui.t("İngilizce", "Türkçe")}">{lang_button}</a>'
        f'<a class="mg-icon-button" href="{address(ui, page, theme=mode_button, present=ui.presenting)}" aria-label="{theme_label}" title="{theme_label}">'
        f"{icon('sun' if ui.dark else 'moon')}</a>"
        f'<a class="mg-github" href="{REPO_URL}" target="_blank" rel="noopener noreferrer" aria-label="GitHub">{icon("github")}<span>GitHub</span></a>'
        f"{action}</nav></div></header>"
    )
    if page and not ui.presenting:
        content += sidebar(ui, page, PAGES, icon, brand)
    st.html(content + f"<script>{SHORTCUTS}</script>", unsafe_allow_javascript=True)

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
    elif page:
        if st.session_state.get("nav_page") != page:
            st.session_state.nav_page = page
        with st.container(key="research-nav"):
            st.radio(
                ui.t("Sayfalar", "Pages"),
                choices,
                key="nav_page",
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
        links = f'<a href="https://github.com/{handle}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>'
        if portfolio:
            links += f'<a href="{portfolio}" target="_blank" rel="noopener noreferrer">{ui.t("Portfolyo", "Portfolio")} ↗</a>'
        cards.append(
            f"<article>{wordmark(handle)}<strong>{name}</strong><div>{links}</div></article>"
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
