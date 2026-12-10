"""Landing page and shared developer links."""

from html import escape
from urllib.parse import urlencode

PEOPLE = (
    ("İlhan Kılıç", "ilhanbuilds", "https://ilhanbuilds.github.io/"),
    ("Eda Karakoç", "edakarakocc", "https://edakarakocc.github.io/"),
)


def address(ui, page=None, *, lang=None, theme=None):
    params = {
        "lang": lang or ui.lang,
        "theme": theme or ("dark" if ui.dark else "light"),
    }
    if page:
        params["page"] = page
    return "?" + escape(urlencode(params))


def wordmark(handle):
    if handle == "ilhanbuilds":
        return '<span class="ilhan"><b>/</b>ilhan<b>builds</b></span>'
    return '<span class="eda"><b>/</b>eda<b>karakocc</b></span>'


def person_links(ui, handle, portfolio):
    return (
        f'<a href="https://github.com/{handle}" target="_blank" rel="noopener noreferrer">GitHub</a>'
        f'<a href="{portfolio}" target="_blank" rel="noopener noreferrer">{ui.t("Portfolyo", "Portfolio")}</a>'
    )


def landing(ui, stats, icon, test_run=None):
    numbers = "".join(
        f"<div><dt>{label}</dt><dd>{ui.n(value)}</dd></div>" for label, value in stats
    )
    evidence = ""
    if test_run:

        def percent(key):
            result = f"{test_run['metrics'][key]:.2%}"
            return result if ui.lang == "en" else "%" + result[:-1].replace(".", ",")

        evidence = (
            f'<p class="mg-model-summary"><strong>{escape(test_run["algorithm"])}</strong>'
            f"<span>{ui.t('15 saniyelik analiz', '15-second analysis')}</span>"
            f"<span>{ui.t('Arşiv test doğruluğu', 'Archive test accuracy')} <strong>{percent('accuracy')}</strong></span>"
            f"<span>Macro F1 <strong>{percent('macro_f1')}</strong></span></p>"
        )
    signatures = "".join(
        f'<div class="mg-signature">{wordmark(handle)}<span class="mg-signature-name">{name}</span>'
        f'<div class="developer-links" aria-label="{name}">{person_links(ui, handle, portfolio)}</div></div>'
        for name, handle, portfolio in PEOPLE
    )
    return f"""
    <div class="mg-landing">
      <section class="mg-hero" aria-labelledby="mg-hero-title">
        <div class="mg-hero-copy">
          <p class="mg-kicker"><span></span>{
        ui.t(
            "Davranış analizi · Araştırma projesi",
            "Behavioural analysis · Research project",
        )
    }</p>
          <h1 id="mg-hero-title">{
        ui.t("Her hareketin bir karakteri vardır.", "Every movement has a character.")
    }</h1>
          <p class="mg-lede">{
        ui.t(
            "Fare hareketlerinden insan ve bot davranışlarını analiz eden makine öğrenmesi tabanlı araştırma platformu.",
            "A machine learning research platform for analysing human and bot behaviour through mouse movement.",
        )
    }</p>
          <div class="mg-ctas">
            <a class="mg-button mg-primary" href="{address(ui, "demo")}">{
        ui.t("Modeli dene", "Try the model")
    }{icon("play")}</a>
            <a class="mg-button mg-secondary" href="{address(ui, "trajectories")}">{
        ui.t("Yörüngeleri incele", "Explore trajectories")
    }{icon("arrow")}</a>
          </div>
          {evidence}
        </div>
        <figure class="mg-specimen">
          <figcaption><span>{icon("trajectories")}{
        ui.t("Fare yörüngesi", "Mouse trajectory")
    }</span>
          <span class="mg-specimen-tag">{
        ui.t("Temsili animasyon", "Illustrative animation")
    }</span></figcaption>
          <canvas class="mg-hero-canvas" role="img"
            aria-label="{
        ui.t(
            "İnsan, orta düzey bot ve gelişmiş bot için üç temsili yörünge",
            "Three illustrative trajectories for human, moderate bot and advanced bot",
        )
    }"
            data-human="{ui.t("İnsan", "Human")}" data-moderate="{
        ui.t("Orta bot", "Moderate bot")
    }"
            data-advanced="{ui.t("Gelişmiş bot", "Advanced bot")}"></canvas>
          <div class="mg-specimen-footer"><span><i></i>{
        ui.t("Hareket izi", "Motion path")
    }</span><span>{ui.t("Yön", "Direction")} {icon("arrow")}</span></div>
        </figure>
      </section>
      <dl class="mg-stats" aria-label="{
        ui.t("Araştırma istatistikleri", "Research statistics")
    }">{numbers}</dl>
      <section class="mg-credits" aria-label="{ui.t("Geliştiriciler", "Developers")}">
        <p>{
        ui.t(
            "İzmir Bakırçay Üniversitesi · Bilgisayar Mühendisliği · 2026",
            "İzmir Bakırçay University · Computer Engineering · 2026",
        )
    }</p>
        <div class="mg-signatures">{signatures}</div>
      </section>
    </div>
    """
