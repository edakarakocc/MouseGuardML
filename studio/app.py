"""MouseGuard ML Studio. Run with streamlit run studio/app.py."""

from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st
from streamlit.components.v1 import declare_component

import charts
from archive import map_sessions, parse_trace, phase1_root, raw_path, read_raw
from data import (
    CLASSES,
    FEATURES,
    ROOT,
    SPLITS,
    class_title,
    read_features,
    search_features,
)
from model import METRICS, read_artifact_metadata, read_report
from traces import read_browser_recording

HERE = Path(__file__).resolve().parent
PAGES = (
    "Overview",
    "Dataset Explorer",
    "Trajectory Explorer",
    "Live Test",
    "Bot Lab",
    "Model Analytics",
    "About",
)
STYLE = (HERE / "style.css").read_text(encoding="utf-8")
canvas = declare_component("mouseguard_canvas", path=str(HERE / "component"))
PALETTES = {
    False: (
        "#f6f8fc",
        "#edf3fa",
        "#ffffff",
        "#142940",
        "#51657e",
        "#d7e2ef",
        "#235eae",
        "#e5effd",
        "#245faa",
    ),
    True: (
        "#101a2b",
        "#132239",
        "#182941",
        "#e8f0ff",
        "#acbfd9",
        "#3a4f6b",
        "#8bb9ff",
        "#253e60",
        "#2b62a9",
    ),
}


def intro(title, description, section):
    st.html(
        f'<header class="studio-intro"><p class="eyebrow">{escape(section)}</p>'
        f'<h1>{escape(title)}</h1><p class="description">{escape(description)}</p></header>'
    )


def facts(items):
    cards = "".join(
        f'<div class="studio-fact"><span>{escape(label)}</span><strong>{escape(str(value))}</strong></div>'
        for label, value in items
    )
    st.html(f'<div class="studio-facts">{cards}</div>')


def note(message):
    st.html(f'<div class="studio-note">{escape(message)}</div>')


def navigate(page):
    st.session_state.page = page


@st.cache_data(max_entries=4, show_spinner=False)
def features(csv_versions):
    return read_features()


@st.cache_data(ttl=45, max_entries=4, show_spinner=False)
def verified_sessions(root, frame):
    return map_sessions(root, frame)


@st.cache_data(max_entries=18, show_spinner=False)
def visual_trace(path, session, title, file_version):
    trace, _, backsteps = parse_trace(read_raw(path, session), title)
    return trace, backsteps


def add_ids(frame, mapping):
    return frame.assign(
        session=[
            mapping.get((row.split, row.row), ("", ""))[0] for row in frame.itertuples()
        ]
    )


def page_overview(frame, mapping, dark):
    intro(
        "Fare davranışı analiz stüdyosu",
        "Phase 1 oturumlarını inceleyin, ham yörüngeleri oynatın veya kendi fare hareketinizi kaydedin.",
        "MouseGuard ML Studio",
    )
    counts = frame["split"].value_counts()
    facts(
        (
            ("Toplam oturum", len(frame)),
            ("Train", counts.get("Train", 0)),
            ("Test", counts.get("Test", 0)),
            ("Sayısal özellik", len(FEATURES)),
        )
    )
    first, second, third = st.columns(3)
    first.button(
        "Veri setini keşfet",
        type="primary",
        width="stretch",
        on_click=navigate,
        args=("Dataset Explorer",),
    )
    second.button(
        "Yörüngeleri incele",
        width="stretch",
        on_click=navigate,
        args=("Trajectory Explorer",),
    )
    third.button(
        "Canlı testi aç", width="stretch", on_click=navigate, args=("Live Test",)
    )
    left, right = st.columns(2)
    with left:
        st.subheader("Eğitim / test")
        st.plotly_chart(
            charts.distribution(frame, dark, split=True),
            theme=None,
            key="overview-split",
        )
    with right:
        st.subheader("Sınıf dağılımı")
        st.plotly_chart(
            charts.distribution(frame, dark), theme=None, key="overview-class"
        )
    note(
        f"Faz 1 ham arşiviyle doğrulanan eşleşme: {len(mapping)}/{len(frame)}. "
        "Studio’da canlı tahmin modeli bağlı değil."
    )
    with st.expander("Veri akışı ve on özellik"):
        st.markdown(
            "Faz 1 anotasyonları → ham fare kayıtları → Eda’nın notebook’u → "
            "salt okunur özellik CSV’leri → Studio keşif ekranları."
        )
        st.dataframe(
            [
                {"Sütun": key, "Özellik": title, "Hesap": detail}
                for key, (title, detail) in FEATURES.items()
            ],
            hide_index=True,
        )


def open_trajectory(selections):
    st.session_state.trajectory_selection = selections
    navigate("Trajectory Explorer")


def page_dataset(frame, mapping, dark):
    intro(
        "Dataset Explorer",
        "Eğitim ve test satırlarını filtreleyin, karşılaştırın ve ham kayıtları açın.",
        "Faz 1 · Özellik tabloları",
    )
    if not mapping:
        st.caption(
            "Doğrulanmış ham kayıt bulunmuyor. Özellik tabloları kullanılabilir."
        )
    first, second, third = st.columns([1, 2, 2])
    split = first.selectbox("Veri ayrımı", ("Tümü", *SPLITS))
    labels = second.multiselect(
        "Sınıflar", tuple(CLASSES), default=list(CLASSES), format_func=class_title
    )
    query = third.text_input(
        "Oturum, sınıf veya değer ara",
        placeholder="Örn. Human, Train veya oturum kimliği",
    )
    subset = frame[
        frame["label"].isin(labels) & ((frame["split"] == split) | (split == "Tümü"))
    ]
    subset = search_features(subset, query)
    st.caption(f"{len(subset)} / {len(frame)} satır · Tablo başlıklarından sıralayın.")
    if subset.empty:
        st.info("Bu filtrelerle eşleşen satır bulunamadı.")
        return
    tab, distributions, stats = st.tabs(("Oturumlar", "Dağılımlar", "İstatistikler"))
    with tab:
        output = subset.copy()
        output["label"] = output["label"].map(class_title)
        id_column = ("session",) if mapping else ()
        output = output.loc[:, ["split", "row", "label", *id_column, *FEATURES]]
        key = f"table/{split}/{','.join(labels)}/{query}"
        selection = st.dataframe(
            output,
            hide_index=True,
            height=390,
            on_select="rerun",
            selection_mode="single-row",
            key=key,
            column_config={
                "split": "Ayrım",
                "row": "CSV sıra",
                "label": "Sınıf",
                "session": "Doğrulanmış oturum",
                **{field: title for field, (title, _) in FEATURES.items()},
            },
        )
        if selection.selection.rows:
            row = subset.iloc[selection.selection.rows[0]]
            if row["session"]:
                st.button(
                    "Seçili oturumu Trajectory Explorer’da aç",
                    type="primary",
                    on_click=open_trajectory,
                    args=([f"{row['split']}:{row['row']}"],),
                )
            else:
                st.info("Bu satır için doğrulanmış ham oturum bulunamadı.")
        else:
            st.caption("Ham hareketleri açmak için tablodan bir satır seçin.")
    with distributions:
        feature = st.selectbox(
            "Grafik özelliği",
            tuple(FEATURES),
            format_func=lambda name: FEATURES[name][0],
        )
        st.caption(FEATURES[feature][1])
        left, right = st.columns(2)
        with left:
            st.subheader("Sınıf bazlı kutu grafiği")
            st.plotly_chart(
                charts.feature_chart(subset, feature, FEATURES[feature][0], dark),
                theme=None,
            )
        with right:
            st.subheader("Özellik dağılımı")
            st.plotly_chart(
                charts.feature_chart(
                    subset, feature, FEATURES[feature][0], dark, histogram=True
                ),
                theme=None,
            )
        st.subheader("Pearson korelasyonu")
        st.caption(
            "Sabit veya yetersiz sayıdaki değerler için korelasyon alanı boş kalabilir."
        )
        st.plotly_chart(charts.correlation(subset, FEATURES, dark), theme=None)
    with stats:
        values = subset[list(FEATURES)]
        summary = values.describe().T.rename_axis("Özellik")
        summary.insert(0, "Eksik", values.isna().sum())
        st.dataframe(summary, height=390)
        st.caption(
            f"Filtrelenen sayısal hücrelerde toplam {int(values.isna().sum().sum())} eksik değer."
        )


def page_trajectory(frame, mapping, root, dark):
    intro(
        "Trajectory Explorer",
        "Bir ile üç kaydı aynı zaman çizelgesinde oynatın ve hareket profillerini inceleyin.",
        "Ham hareket analizi",
    )
    row_map = {
        f"{row.split}:{row.row}": row for row in frame.itertuples() if row.session
    }
    local = {
        kind: st.session_state[f"recording_{kind}"]
        for kind in ("live", "lab")
        if f"recording_{kind}" in st.session_state
    }
    if not mapping:
        note(
            "Ham Faz 1 verisi kullanılamıyor veya doğrulanamadı. Canlı ve yerel sentetik kayıtlar açılabilir."
        )
    if not (row_map or local):
        st.button("Canlı fare kaydı başlat", on_click=navigate, args=("Live Test",))
        return

    def label(key):
        if key in local:
            return local[key].title
        row = row_map[key]
        return f"{class_title(row.label)} · {row.split} #{row.row} · {row.session}"

    options = [*local, *row_map]
    compare = [
        next((key for key, row in row_map.items() if row.label == kind), None)
        for kind in CLASSES
    ]
    if all(compare):
        st.button("Üç sınıfı karşılaştır", on_click=open_trajectory, args=(compare,))
    if "live" in local and "lab" in local:
        st.button(
            "Canlı kayıt ve Bot Lab’i karşılaştır",
            on_click=open_trajectory,
            args=(["live", "lab"],),
        )
    current = st.session_state.get("trajectory_selection")
    if current is None:
        st.session_state.trajectory_selection = [options[0]]
    elif any(key not in options for key in current):
        st.session_state.trajectory_selection = [
            key for key in current if key in options
        ]
    selected = st.multiselect(
        "Oturum seçimi",
        options,
        format_func=label,
        key="trajectory_selection",
        max_selections=3,
        placeholder="En fazla üç oturum seçin",
    )
    if not selected:
        st.info("Görselleştirmek için bir oturum seçin.")
        return
    traces = []
    details = []
    backsteps = 0
    for key in selected:
        if key in local:
            traces.append(local[key])
        else:
            row = row_map[key]
            session, group = mapping[(row.split, row.row)]
            try:
                path = raw_path(root, group, session)
                trace, corrections = visual_trace(
                    path, session, class_title(row.label), path.stat().st_mtime_ns
                )
            except (OSError, ValueError):
                st.warning(f"{row.split} #{row.row} ham kaydı okunamadı.")
                continue
            traces.append(trace)
            backsteps += corrections
            details.append(
                {
                    "Sınıf": class_title(row.label),
                    "Ayrım": row.split,
                    "CSV sıra": row.row,
                    **{FEATURES[field][0]: getattr(row, field) for field in FEATURES},
                }
            )
    if traces:
        if details:
            st.caption(
                "Faz 1 zaman birimi kaynakta belirtilmiyor. Oynatıcı 1× hızda saniyede 1.000 kaynak birimi "
                "ilerler. L/R işaretleri tıklamadan önceki kaydedilmiş harekete yerleştirilir. "
                "Hız rengi aynı birimi paylaşan oturumlarda ortak ölçek kullanır."
            )
        if backsteps:
            st.caption(
                f"{backsteps} geri giden kaynak zaman farkı, oynatma sırasını korumak için "
                "görünüm saatinde sıfır bekleme olarak gösteriliyor. Ham kayıt değişmedi."
            )
        canvas(
            view="trajectory",
            identity="trajectory/" + "/".join(selected),
            dark=dark,
            traces=[trace.component_data() for trace in traces],
            key="trajectory-workbench",
        )
    if details:
        with st.expander("Seçilen oturumların CSV özellikleri", expanded=True):
            st.dataframe(details, hide_index=True)


def page_capture(dark, source):
    live = source == "live"
    title = "Live Test" if live else "Bot Lab"
    desc = (
        "Kendi hareketinizi yalnızca görünen test alanında kaydedin ve yörüngenizi inceleyin."
        if live
        else "Sabit sentetik etkileşimleri Studio’nun yerel oynatıcısında inceleyin."
    )
    intro(title, desc, "Etkileşim alanı" if live else "Kontrollü senaryolar")
    note(
        "Model hazır değil. Bu ekranda tahmin üretilmiyor."
        if live
        else "Bu kayıtlar sentetiktir. Akademik veri tablolarına eklenmez."
    )
    value = canvas(view=source, identity=source, dark=dark, key=f"{source}-workbench")
    key = f"recording_{source}"
    if isinstance(value, dict) and value.get("schema") == 1:
        if value.get("action") == "clear":
            st.session_state.pop(key, None)
        if value.get("action") == "save" and value.get(
            "request"
        ) != st.session_state.get(f"{source}_request"):
            st.session_state[f"{source}_request"] = value.get("request")
            try:
                st.session_state[key] = read_browser_recording(value, source)
            except ValueError as error:
                st.warning(str(error))
    if key in st.session_state:
        st.caption("Kayıt bu Streamlit oturumunun belleğinde saklanıyor.")
        st.button(
            "Kaydı Trajectory Explorer’da aç",
            on_click=open_trajectory,
            args=([source],),
        )


def page_model():
    intro(
        "Model Analytics",
        "Eda’nın akademik eğitim hattından gelen değerlendirme sonuçları.",
        "Model durumu",
    )
    try:
        report = read_report()
        artifact = read_artifact_metadata()
    except (OSError, ValueError) as error:
        st.warning(f"Değerlendirme raporu okunamadı. {error}")
        return
    if report is None:
        note(
            "Model artefaktı bağlı. Doğrulanmış değerlendirme raporu bulunmuyor."
            if artifact
            else "Model eğitimi henüz tamamlanmadı. Yapılandırılmış değerlendirme raporu bulunmuyor."
        )
        st.caption(
            "Gerçek değerlendirme raporu bağlandığında ölçülen değerler burada görünür."
        )
    else:
        st.subheader(report["model"])
        st.caption(f"Sürüm {report['version']} · {report['split']}")
        facts(
            (METRICS[key], f"{value:.3f}") for key, value in report["metrics"].items()
        )
        if matrix := report.get("confusion"):
            labels = [class_title(label) for label in matrix["labels"]]
            st.subheader("Confusion matrix")
            st.caption(
                "Satırlar gerçek sınıfı, sütunlar tahmin edilen sınıfı gösterir."
            )
            st.dataframe(pd.DataFrame(matrix["counts"], index=labels, columns=labels))
        note("Bu rapor görüntüleme içindir. Canlı tahmin bağlantısı kapalı.")
    if artifact:
        name, size, digest = artifact
        st.subheader("Model artefaktı")
        st.text(f"{name} · {size:,} bayt")
        st.code(digest, language=None)


def page_about():
    intro(
        "About",
        "Akademik çalışma, veri kaynağı ve Studio’nun sorumlulukları.",
        "MouseGuard ML · v0.1.0",
    )
    st.markdown(
        "### Proje\n"
        "MouseGuard ML, oturum düzeyinde fare hareketlerinin davranış analizi için kullanımını inceler. "
        "Eda’nın özgün notebook’ları akademik özellik tablolarını üretir. Studio bu tabloları okur, "
        "ham izleri gösterir ve tarayıcı oturumlarını görselleştirir.\n\n"
        "### Veri kaynağı\n"
        "Iliou ve çalışma arkadaşlarının Web Bot Detection Dataset koleksiyonunun Faz 1 fare kayıtları "
        "ve anotasyonları kullanılır. M4D yayımlayıcısı CC BY-NC-SA lisansı belirtir. "
        "[Veri seti](https://m4d.iti.gr/web-bot-detection-dataset/) · "
        "[Akademik çalışma](https://eprints.bournemouth.ac.uk/36055/)\n\n"
        "### Teknoloji ve kayıt kapsamı\n"
        "Streamlit, pandas, Plotly ve tarayıcı Canvas API’si kullanılır. Canlı kayıt yalnızca test alanında "
        "etkindir. JSON indirme yerelde gerçekleşir ve açıkça Explorer’a kaydedilen kayıtlar yalnızca oturum "
        "belleğinde tutulur. Bot Lab senaryoları akademik veri tablolarından bağımsızdır."
    )


def main():
    st.set_page_config(page_title="MouseGuard ML Studio", layout="wide")
    st.sidebar.html(
        '<div class="studio-brand"><span class="studio-mark" aria-hidden="true">MG</span>'
        "<div><strong>MouseGuard ML</strong><small>Interactive Studio</small></div></div>"
    )
    page = st.sidebar.radio("Sayfalar", PAGES, key="page", label_visibility="collapsed")
    st.sidebar.divider()
    dark = st.sidebar.toggle("Koyu tema", key="dark_theme")
    st.sidebar.caption("Faz 1 · Studio v0.1.0")
    names = (
        "bg",
        "nav",
        "surface",
        "ink",
        "muted",
        "border",
        "blue",
        "blue-soft",
        "blue-solid",
    )
    colors = ";".join(
        f"--studio-{name}:{color}" for name, color in zip(names, PALETTES[dark])
    )
    st.html(f"<style>:root{{{colors}}}{STYLE}</style>")
    if page in PAGES[:3]:
        try:
            stamps = tuple(
                (ROOT / "prepared_data" / f"{split.lower()}.csv").stat().st_mtime_ns
                for split in SPLITS
            )
            frame = features(stamps)
        except (OSError, ValueError, pd.errors.ParserError) as error:
            st.error(f"Özellik CSV’leri okunamadı. {error}")
            return
        root = phase1_root()
        try:
            mapping = verified_sessions(root, frame) if root.is_dir() else {}
        except (OSError, ValueError):
            mapping = {}
            st.warning(
                "Faz 1 anotasyonları okunamadı. Doğrulanmamış kimlikler gizlendi."
            )
        if page == "Overview":
            page_overview(frame, mapping, dark)
        elif page == "Dataset Explorer":
            page_dataset(add_ids(frame, mapping), mapping, dark)
        else:
            page_trajectory(add_ids(frame, mapping), mapping, root, dark)
    elif page in ("Live Test", "Bot Lab"):
        page_capture(dark, "live" if page == "Live Test" else "lab")
    elif page == "Model Analytics":
        page_model()
    else:
        page_about()


if __name__ == "__main__":
    main()
