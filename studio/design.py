"""Shared trajectory experiment and split controls."""

import streamlit as st

import research as data


EXPERIMENTS = {
    data.FULL: ("Tam oturum", "Full session"),
    **{key: (f"{seconds} sn", f"{seconds} s") for key, seconds in data.WINDOWS.items()},
    data.CLICK: ("Tıklama", "Click"),
}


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
