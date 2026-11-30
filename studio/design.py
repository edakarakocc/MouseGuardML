"""Shared Studio controls and the paginated, read-only feature table."""

from html import escape
from math import ceil

import streamlit as st

import research as data
from interface import icon

SHORT_NAMES = {
    "movement_count": ("Hareket", "Moves"),
    "total_time": ("Süre", "Time"),
    "total_distance": ("Yol", "Path"),
    "max_speed": ("Maks. hız", "Max speed"),
    "min_speed": ("Min. hız", "Min speed"),
    "avg_speed": ("Ort. hız", "Mean speed"),
    "straightness": ("Doğrusallık", "Straightness"),
    "speed_std": ("Hız sapması", "Speed SD"),
}
EXPERIMENTS = {
    data.FULL: ("Tam oturum", "Full session"),
    **{key: (f"{seconds} sn", f"{seconds} s") for key, seconds in data.WINDOWS.items()},
    data.CLICK: ("Tıklama", "Click"),
}
PAGE_SIZE = 10


def segments(ui, mapping, label, key, *, default=None):
    default = default if default in mapping else next(iter(mapping))

    def keep_selection():
        if st.session_state[key] is None:
            st.session_state[key] = default

    selection = st.segmented_control(
        label,
        tuple(mapping),
        default=default,
        key=key,
        on_change=keep_selection,
        format_func=lambda option: ui.name(mapping, option),
        label_visibility="collapsed",
    )
    return selection or default


def experiment(ui, key, *, default=data.SHORT, options=EXPERIMENTS):
    return segments(ui, options, ui.t("Deney", "Experiment"), key, default=default)


def split_control(ui, key, *, default="train"):
    return segments(
        ui, data.SPLITS, ui.t("Veri ayrımı", "Data split"), key, default=default
    )


def class_filter(ui):
    active = st.segmented_control(
        ui.t("Sınıflar", "Classes"),
        tuple(data.CLASSES),
        default=list(data.CLASSES),
        key="selected-classes",
        format_func=ui.label,
        selection_mode="multi",
        label_visibility="collapsed",
    )
    return active or []


def compact_stats(items, ui):
    entries = "".join(
        f"<div><dt>{escape(label)}</dt><dd>{ui.n(int(number))}</dd></div>"
        for label, number in items
    )
    st.html(f'<dl class="compact-stats">{entries}</dl>')


def empty(title, detail, kind):
    st.html(
        f'<section class="studio-empty">{icon(kind)}<div><h2>{escape(title)}</h2>'
        f"<p>{escape(detail)}</p></div></section>"
    )


def feature_table(canvas, frame, ui, scope, on_trace=None):
    slot = "dataset-table"
    state_key = "dataset-table-state"
    state = st.session_state.get(state_key)
    if state is None or state["scope"] != scope:
        state = {"scope": scope, "page": 1, "sort": "row", "ascending": True}
        st.session_state[state_key] = state
    order = state["sort"]
    ascending = state["ascending"]
    ordered = (
        frame.sort_index(ascending=ascending)
        if order == "row"
        else frame.sort_values(order, ascending=ascending, kind="stable")
    )
    pages = ceil(len(ordered) / PAGE_SIZE)
    page = min(state["page"], pages)
    visible = ordered.iloc[(page - 1) * PAGE_SIZE : page * PAGE_SIZE]
    valid_rows = set(visible.index)
    identity = repr((scope, page, order, ascending))
    columns = [
        ["row", "#", ui.t("CSV sıra numarası", "CSV row number")],
        ["label", ui.t("Sınıf", "Class"), ui.t("Araştırma sınıfı", "Research class")],
        *[[key, ui.name(SHORT_NAMES, key), ui.feature(key)] for key in data.FEATURES],
    ]

    def changed():
        event = st.session_state.get(slot)
        if not isinstance(event, dict) or event.get("identity") != identity:
            return
        value = event.get("value")
        action = event.get("action")
        if action == "page" and type(value) is int and 1 <= value <= pages:
            state["page"] = value
        elif action == "sort" and value in ("row", "label", *data.FEATURES):
            state.update(
                page=1, sort=value, ascending=not ascending if value == order else True
            )
        elif (
            action == "trajectory"
            and on_trace is not None
            and type(value) is int
            and value in valid_rows
        ):
            on_trace(value)

    canvas(
        view="table",
        key=slot,
        identity=identity,
        dark=ui.dark,
        lang=ui.lang,
        rows=[
            [int(index), *values]
            for index, *values in visible[["label", *data.FEATURES]].itertuples(
                name=None
            )
        ],
        classes={key: ui.label(key) for key in data.CLASSES},
        columns=columns,
        page=page,
        pages=pages,
        count=len(ordered),
        order=order,
        ascending=ascending,
        trajectory=on_trace is not None,
        on_change=changed,
    )
