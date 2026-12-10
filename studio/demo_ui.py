"""Demo inputs and results around the shared academic inference adapter."""

import logging
from html import escape

import streamlit as st

import research as data
from components import canvas
from demo_archive import BOT_LABELS, SPLIT, select_index, verify_case
from inference import (
    WINDOW_MS,
    InsufficientMovement,
    ModelUnavailable,
    capture_features,
    predict,
)
from interface import font_css, heading
from trajectory_source import open_group

LOGGER = logging.getLogger("mouseguard.studio")
SLOT = "product-demo"
RESULT = "product-demo-result"


ARCHIVE = "product-demo-archive"
PREVIOUS = "product-demo-previous"
DATA_ERRORS = (KeyError, OSError, TypeError, ValueError, OverflowError)


def classify(state, values, expected=None):
    try:
        label, probabilities = predict(values)
    except ModelUnavailable as error:
        LOGGER.warning("Demo inference is unavailable: %s", error)
        state[RESULT] = ("unavailable",)
    except DATA_ERRORS:
        LOGGER.warning("Demo model input could not be evaluated", exc_info=True)
        state[RESULT] = ("invalid",)
    else:
        state[RESULT] = ("result", label, probabilities, values, expected)


def handle_event(state, group):
    payload = state.get(SLOT)
    if not isinstance(payload, dict):
        return
    action = payload.get("action")
    if action == "finish_archive":
        saved = state.get(ARCHIVE)
        if saved and saved[0] == payload.get("request") and saved[3] is not None:
            _, label, _, values = state.pop(ARCHIVE)
            classify(state, values, label)
        return
    if action not in ("clear", "start_archive", "predict"):
        return
    state.pop(RESULT, None)
    state.pop(ARCHIVE, None)
    if action == "start_archive":
        request, label = payload.get("request"), payload.get("mode")
        if (
            not isinstance(request, str)
            or len(request) != 32
            or label not in BOT_LABELS
        ):
            return
        try:
            if group is None:
                raise ValueError("Archive link unavailable")
            previous = state.get(PREVIOUS, {})
            index = select_index(group.rows, label, previous.get(label))
            points, values = verify_case(group, index)
        except DATA_ERRORS:
            LOGGER.warning("Archive demo window could not be verified", exc_info=True)
            state[ARCHIVE] = (request, label, None, None)
        else:
            state[PREVIOUS] = {**previous, label: index}
            state[ARCHIVE] = (request, label, points, values)
    elif action == "predict" and payload.get("mode") == "human":
        try:
            values = capture_features(payload.get("points")).iloc[0].to_dict()
        except InsufficientMovement:
            state[RESULT] = ("insufficient",)
        except DATA_ERRORS:
            LOGGER.warning("Invalid live feature window", exc_info=True)
            state[RESULT] = ("invalid",)
        else:
            classify(state, values)


def result_panel(ui):
    result = st.session_state.get(RESULT)
    title = ui.t("Model tahmini", "Model prediction")
    body = f'<p class="demo-empty">{ui.t("Test tamamlandığında sonuç burada görünür.", "The result appears here when the test ends.")}</p>'
    if result and result[0] == "result":
        _, label, probabilities, values, expected = result
        levels = []
        for name in data.CLASSES:
            value = probabilities[name]
            label_text = escape(ui.label(name))
            if value < 0.00005:
                percentage = ui.t("&lt;%0,01", "&lt;0.01%")
            elif value >= 0.99995:
                percentage = ui.t("&gt;%99,99", "&gt;99.99%")
            else:
                number = f"{100 * value:.2f}"
                percentage = ui.t("%" + number.replace(".", ","), number + "%")
            levels.append(
                f'<div data-label="{name}"><dt>{label_text}</dt><dd>{percentage}</dd>'
                f'<meter aria-label="{label_text}" min="0" max="1" value="{value}"></meter></div>'
            )
        if expected is not None:
            outcome = (
                ui.t("Eşleşti", "Match")
                if expected == label
                else ui.t("Eşleşmedi", "Mismatch")
            )
            comparison = (
                f"{ui.t('Etiketli test kaydı', 'Labelled test record')} · "
                f"{ui.t('Gerçek sınıf', 'Actual class')} {ui.label(expected)} · {outcome}"
            )
        else:
            comparison = ui.t("Canlı fare kaydı", "Live mouse recording")
        title += f' <span data-label="{label}">{escape(ui.label(label))}</span>'
        metrics = "".join(
            f"<div><dt>{escape(ui.feature(feature))}</dt><dd>{values[feature]:.5g}</dd></div>"
            for feature in data.FEATURES
        )
        body = (
            f'<p class="demo-source">{escape(comparison)}</p>'
            '<dl class="demo-probabilities">' + "".join(levels) + "</dl>"
            f"<h3>{ui.t('Sekiz hareket özelliği', 'Eight movement features')}</h3>"
            f'<dl class="demo-measurements">{metrics}</dl>'
        )
    elif result:
        messages = {
            "insufficient": ui.t(
                "Yeterli hareket yok. En az 20 fare hareketi ve iki pozitif zaman farkı gerekiyor.",
                "Not enough movement. At least 20 mouse moves and two positive time differences are needed.",
            ),
            "invalid": ui.t(
                "Kayıt okunamadı. Testi yeniden başlat.",
                "The recording could not be read. Restart the test.",
            ),
            "unavailable": ui.t(
                "Model şu anda kullanılamıyor.", "The model is currently unavailable."
            ),
        }
        body = f'<p class="demo-empty" role="status">{messages[result[0]]}</p>'
    st.html(
        f'<section class="demo-results" aria-live="polite"><h2>{title}</h2>{body}</section>'
    )


def live_demo(ui, base):
    heading(
        ui.t("İnsan mısın, bot mu?", "Human or bot?"),
        ui.t(
            "15 saniyelik fare hareketini modelle incele.",
            "Analyse 15 seconds of mouse movement with the model.",
        ),
        compact=True,
    )
    try:
        group = open_group(base, data.MODEL_VARIANT, SPLIT, prefer_package=True)
    except DATA_ERRORS:
        LOGGER.warning("Archive demo manifest could not be verified", exc_info=True)
        group = None
    available = [
        label
        for label in BOT_LABELS
        if group is not None and group.rows.label.eq(label).any()
    ]
    pending = st.session_state.get(ARCHIVE)
    playback = {"request": pending[0], "points": pending[2]} if pending else None
    workbench, result = st.columns((1.6, 1), gap="medium")
    with workbench:
        canvas(
            view="demo",
            key=SLOT,
            on_change=lambda: handle_event(st.session_state, group),
            identity=f"demo/{ui.lang}",
            dark=ui.dark,
            lang=ui.lang,
            windowMs=WINDOW_MS,
            archiveModes=available,
            playback=playback,
            fonts=font_css(),
        )
    with result:
        result_panel(ui)
    st.caption(
        ui.t(
            "Olasılıklar kesin kimlik doğrulaması sağlamaz. Tarayıcı CSS pikseli kullanır. Hareketler oturum belleğinde kalır.",
            "Probabilities cannot establish identity. The browser uses CSS pixels. Motion stays in session memory.",
        )
    )
