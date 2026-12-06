"""Demo inputs and results around the shared academic inference adapter."""

import logging
from html import escape

import streamlit as st

import research as data
from components import canvas
from inference import (
    WINDOW_MS,
    InsufficientMovement,
    ModelUnavailable,
    capture_features,
    predict,
)
from interface import font_css, heading

LOGGER = logging.getLogger("mouseguard.studio")
SLOT = "product-demo"
RESULT = "product-demo-result"


def classify(points, source, expected=None):
    try:
        features = capture_features(points).iloc[0].to_dict()
        label, probabilities = predict(features)
    except InsufficientMovement:
        st.session_state[RESULT] = ("insufficient",)
    except ModelUnavailable as error:
        LOGGER.warning("Demo inference is unavailable: %s", error)
        st.session_state[RESULT] = ("unavailable",)
    except (KeyError, OSError, TypeError, ValueError, OverflowError):
        LOGGER.warning("Invalid demo feature window", exc_info=True)
        st.session_state[RESULT] = ("invalid",)
    else:
        st.session_state[RESULT] = (
            "result",
            label,
            probabilities,
            features,
            source,
            expected,
        )


def changed():
    payload = st.session_state.get(SLOT)
    st.session_state.pop(RESULT, None)
    if not isinstance(payload, dict) or payload.get("action") != "predict":
        return
    mode = payload.get("mode")
    if mode == "human":
        classify(payload.get("points"), "live")
    elif mode in ("moderate_bot", "advanced_bot"):
        classify(payload.get("points"), "synthetic", mode)


def archive_option(ui, base):
    if not (base / "datasets/events").is_dir():
        return
    variant = data.MODEL_VARIANT
    try:
        rows = data.linked(base, variant, "test")
    except (OSError, KeyError, TypeError, ValueError):
        LOGGER.warning("Archive demo manifest could not be verified", exc_info=True)
        return
    if rows is None or rows.empty:
        return
    examples = rows.groupby("label", sort=False).head(3).index
    names = {
        index: f"{ui.label(rows.at[index, 'label'])} · {ui.t('Satır', 'Row')} {index + 1}"
        for index in examples
    }
    with st.container(key="archive-demo", horizontal=True, vertical_alignment="bottom"):
        index = st.selectbox(
            ui.t(
                "Etiketli arşiv kaydı · 15 sn / Test",
                "Labelled archive record · 15 s / Test",
            ),
            list(examples),
            format_func=names.__getitem__,
        )
        if st.button(ui.t("Arşiv kaydını dene", "Test archive record")):
            row = rows.loc[index]
            try:
                trace = data.trace_for(base, row, ui.label(row.label), variant=variant)
            except (OSError, KeyError, TypeError, ValueError):
                LOGGER.warning("Archive demo record could not be read", exc_info=True)
                st.session_state[RESULT] = ("invalid",)
            else:
                classify(trace.points, "archive", row.label)


def result_panel(ui):
    result = st.session_state.get(RESULT)
    title = ui.t("Model tahmini", "Model prediction")
    body = f'<p class="demo-empty">{ui.t("Test tamamlandığında sonuç burada görünür.", "The result appears here when the test ends.")}</p>'
    if result and result[0] == "result":
        _, label, probabilities, values, source, expected = result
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
        comparison = ""
        if source == "archive":
            outcome = (
                ui.t("Eşleşti", "Match")
                if expected == label
                else ui.t("Eşleşmedi", "Mismatch")
            )
            comparison = f"{ui.t('Gerçek arşiv etiketi', 'Actual archive label')} · {ui.label(expected)} · {outcome}"
        elif source == "synthetic":
            comparison = f"{ui.t('Sentetik senaryo', 'Synthetic scenario')} · {ui.label(expected)}"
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
    workbench, result = st.columns((1.6, 1), gap="medium")
    with workbench:
        canvas(
            view="demo",
            key=SLOT,
            on_change=changed,
            identity=f"demo/{ui.lang}",
            dark=ui.dark,
            lang=ui.lang,
            windowMs=WINDOW_MS,
            fonts=font_css(),
        )
        archive_option(ui, base)
    with result:
        result_panel(ui)
    st.caption(
        ui.t(
            "Olasılıklar kesin kimlik doğrulaması sağlamaz. Tarayıcı CSS pikseli kullanır. Hareketler oturum belleğinde kalır.",
            "Probabilities cannot establish identity. The browser uses CSS pixels. Motion stays in session memory.",
        )
    )
