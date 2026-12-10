"""Shared language, branding, navigation and display helpers."""

from base64 import b64encode
from dataclasses import dataclass
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st

from portal import PEOPLE, address, person_links, wordmark
from research import CLASSES, FEATURES

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
STYLE = (HERE / "style.css").read_text(encoding="utf-8")
PORTAL_STYLE = (HERE / "portal.css").read_text(encoding="utf-8")
SHORTCUTS = (HERE / "navigation.js").read_text(encoding="utf-8")
REPO_URL = "https://github.com/edakarakocc/MouseGuardML"
PAGES = {
    None: ("Ana Sayfa", "Home"),
    "demo": ("Canlı Demo", "Live Demo"),
    "trajectories": ("Yörünge Analizi", "Trajectory Analysis"),
    "about": ("Proje Hakkında", "About"),
}
LEGACY_PAGES = {
    "overview": "trajectories",
    "datasets": "trajectories",
    "segmentation": "trajectories",
    "models": "about",
    "optimization": "about",
    "live": "demo",
    "lab": "demo",
}


GLYPHS = {
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M19 5l-1.5 1.5m-11 11L5 19"/>',
    "moon": '<path d="M20.9 13.25A9 9 0 0 1 10.75 3.1 9 9 0 1 0 20.9 13.25Z"/>',
    "arrow": '<path d="M5 12h14m-6-6 6 6-6 6"/>',
    "play": '<path d="M7 4.5v15l12-7.5L7 4.5Z"/>',
    "datasets": '<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v13c0 4 16 4 16 0v-13M4 12c0 4 16 4 16 0"/>',
    "trajectories": '<path d="M3 18c4-1 3-9 7-8s4 9 7 5 1-9 4-10"/>',
    "segmentation": '<path d="M3 7h18M3 17h18M8 5v14m8-14v14"/>',
    "models": '<path d="M4 20V4m0 16h16M9 16v-4m5 4V7m5 9v-7"/>',
    "optimization": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".5"/>',
    "github": '<path d="M8 20c-4 1-4-2-6-2m12 4v-3.9a3.4 3.4 0 0 0-1-2.7c3.4-.4 6.8-1.7 6.8-7.3a5.6 5.6 0 0 0-1.5-3.9c.2-.4.7-1.9-.1-3.8 0 0-1.2-.4-4 1.5a15.4 15.4 0 0 0-7.2 0c-2.8-1.9-4-1.5-4-1.5-.8 1.9-.3 3.4-.1 3.8A5.6 5.6 0 0 0 1.4 8c0 5.5 3.4 6.9 6.8 7.3a3.4 3.4 0 0 0-1 2.7V22" transform="translate(2 1) scale(.9)"/>',
}


@lru_cache(maxsize=10)
def asset(name):
    return b64encode((ASSETS / name).read_bytes()).decode("ascii")


@lru_cache(maxsize=1)
def font_css():
    return (
        f'@font-face{{font-family:Manrope;src:url(data:font/woff2;base64,{asset("manrope-latin-wght-normal.woff2")}) format("woff2");'
        "font-weight:200 800;font-display:swap;unicode-range:U+0000-00FF,U+2000-206F}"
        f'@font-face{{font-family:Manrope;src:url(data:font/woff2;base64,{asset("manrope-latin-ext-wght-normal.woff2")}) format("woff2");'
        "font-weight:200 800;font-display:swap;unicode-range:U+0100-024F}"
    )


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


def shell():
    params = st.query_params
    requested = params.get("page")
    ui = UI(
        "en" if params.get("lang") == "en" else "tr",
        params.get("theme") != "light",
    )
    page = requested if requested in PAGES else LEGACY_PAGES.get(requested)
    if requested != page:
        if page is None:
            del params["page"]
        else:
            params["page"] = page
    mode = "dark" if ui.dark else "light"
    lang_button = ui.t("EN", "TR")
    mode_button = "light" if ui.dark else "dark"
    theme_label = (
        ui.t("Açık tema", "Light theme") if ui.dark else ui.t("Koyu tema", "Dark theme")
    )
    artwork = f".research-mark{{background-image:url(data:image/svg+xml;base64,{asset(f'symbol-{mode}.svg')})}}"
    artwork += "".join(
        f".mg-icon-{name}{{--mg-icon:url(data:image/svg+xml;base64,{glyph_data(name)})}}"
        for name in GLYPHS
    )
    st.html(f"<style>{font_css()}{STYLE}{PORTAL_STYLE}{artwork}</style>")
    brand = (
        f'<a class="research-brand" href="{address(ui)}" aria-label="MouseGuard ML">'
        '<span class="research-mark" aria-hidden="true"></span><strong>MouseGuard <b>ML</b></strong></a>'
    )
    section = page or "landing"
    destinations = "".join(
        f'<a href="{address(ui, key)}"'
        + (' aria-current="page"' if page == key else "")
        + f">{ui.name(PAGES, key)}</a>"
        for key in PAGES
    )
    content = (
        f'<header class="research-top" data-mode="{mode}" data-language="{ui.lang}" '
        f'data-section="{section}" data-favicon="{asset("favicon.svg")}">'
        f'<div class="mg-top-inner">{brand}'
        f'<nav class="mg-product-nav" aria-label="{ui.t("Ana bölümler", "Main sections")}">{destinations}</nav>'
        f'<nav class="research-actions" '
        f'aria-label="{ui.t("Uygulama seçenekleri", "App controls")}">'
        f'<a class="mg-icon-button mg-language" href="{address(ui, page, lang=lang_button.lower())}" '
        f'aria-label="{ui.t("İngilizce", "Türkçe")}">{lang_button}</a>'
        f'<a class="mg-icon-button mg-theme" href="{address(ui, page, theme=mode_button)}" aria-label="{theme_label}" title="{theme_label}">'
        f"{icon('sun' if ui.dark else 'moon')}</a>"
        f'<a class="mg-github" href="{REPO_URL}" target="_blank" rel="noopener noreferrer" aria-label="GitHub">{icon("github")}<span>GitHub</span></a>'
        "</nav></div></header>"
    )
    st.html(content + f"<script>{SHORTCUTS}</script>", unsafe_allow_javascript=True)
    return ui, page


def heading(title, subtitle, *, compact=False):
    style = "research-heading compact-heading" if compact else "research-heading"
    copy = f"<p>{escape(subtitle)}</p>" if subtitle else ""
    st.html(f'<div class="{style}"><h1>{escape(title)}</h1>{copy}</div>')


def note(message):
    st.html(f'<p class="research-note">{escape(message)}</p>')


def people(ui):
    profiles = "".join(
        f"<div>{wordmark(handle)}<strong>{name}</strong>"
        f'<div class="developer-links" aria-label="{name}">{person_links(ui, handle, portfolio)}</div></div>'
        for name, handle, portfolio in PEOPLE
    )
    st.html(
        f'<section class="research-people" aria-label="{ui.t("Geliştiriciler", "Developers")}">{profiles}</section>'
    )
