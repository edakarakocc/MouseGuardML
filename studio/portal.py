"""Landing page markup and Studio navigation."""

from html import escape
from urllib.parse import urlencode

PEOPLE = (
    ("İlhan Kılıç", "ilhanbuilds", "https://ilhanbuilds.github.io/"),
    ("Eda Karakoç", "edakarakocc", "https://edakarakocc.github.io/"),
)
GROUPS = (
    (
        ("Araştırma", "Research"),
        ("overview", "datasets", "trajectories", "segmentation"),
    ),
    (("Makine Öğrenmesi", "Machine Learning"), ("models", "optimization")),
    (("Test Ortamı", "Test Environment"), ("lab",)),
    (("Proje", "Project"), ("about",)),
)


def address(ui, page=None, *, lang=None, theme=None):
    params = {
        "lang": lang or ui.lang,
        "theme": theme or ("dark" if ui.dark else "light"),
    }
    if page:
        params["page"] = page
    return "?" + escape(urlencode(params))


def sidebar(ui, page, pages, icon, brand):
    groups = []
    for label, keys in GROUPS:
        links = []
        for key in keys:
            active = ' aria-current="page"' if key == page else ""
            links.append(
                f'<a href="{address(ui, key)}" data-page-index="{tuple(pages).index(key)}"{active}>'
                f"{icon(key)}<span>{ui.name(pages, key)}</span></a>"
            )
        groups.append(f"<section><h2>{ui.t(*label)}</h2>{''.join(links)}</section>")
    name = ui.t("Stüdyo sayfaları", "Studio pages")
    return (
        '<button class="mg-scrim" type="button" tabindex="-1" aria-hidden="true"></button>'
        f'<aside class="mg-sidebar" id="mg-sidebar" aria-label="{name}">'
        f'<div class="mg-sidebar-brand">{brand}<span>{ui.t("Araştırma Stüdyosu", "Research Studio")}</span></div>'
        f'<nav aria-label="{name}">{"".join(groups)}</nav>'
        '<p class="mg-sidebar-version">MouseGuard ML <span>v0.6.0</span></p></aside>'
    )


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
    blocks = (
        (
            "trajectories",
            "trace",
            ui.t("Fare davranışlarının analizi", "Mouse behaviour analysis"),
            ui.t(
                "Gerçek insan, orta bot ve gelişmiş bot oturumlarını eşzamanlı yörüngelerle inceleyin.",
                "Inspect synchronized trajectories from real human, moderate-bot and advanced-bot sessions.",
            ),
            ui.t("Yörüngeleri incele", "Explore trajectories"),
        ),
        (
            "datasets",
            "windows",
            ui.t("Makine öğrenmesi deneyleri", "Machine learning experiments"),
            ui.t(
                "Tam oturum ve bölünmüş pencerelerde sekiz ortak hareket özelliğinin dağılımını karşılaştırın.",
                "Compare the distribution of eight movement features across full sessions and segmented windows.",
            ),
            ui.t("Veri setlerini aç", "Browse datasets"),
        ),
        (
            "demo",
            "input",
            ui.t("Canlı insan ve bot tespiti", "Live human and bot detection"),
            ui.t(
                "15 saniyelik fare hareketini kaydedip modelin sınıf olasılıklarını inceleyin.",
                "Record 15 seconds of mouse movement and explore the model’s class probabilities.",
            ),
            ui.t("Canlı demoyu aç", "Try the live demo"),
        ),
    )
    details = {
        "trace": f'<div class="mg-motif-trace">{icon("trajectories")}{icon("trajectories")}{icon("trajectories")}</div>',
        "windows": '<div class="mg-motif-windows"><span>2 s</span><span>5 s</span><span>10 s</span><span>15 s</span><span>30 s</span></div>',
        "input": f'<div class="mg-motif-input">{icon("live")}<i></i><i></i><i></i><i></i><i></i><i></i>{icon("cursor")}</div>',
    }
    sections = "".join(
        f'<article><div class="mg-motif" aria-hidden="true">{details[kind]}</div>'
        f'<h3>{title}</h3><p>{description}</p><a href="{address(ui, page)}">{link}{icon("arrow")}</a></article>'
        for page, kind, title, description, link in blocks
    )
    numbers = "".join(
        f"<div><dt>{label}</dt><dd>{ui.n(value)}</dd></div>" for label, value in stats
    )
    evidence = ""
    if test_run:
        accuracy = f"{test_run['metrics']['accuracy']:.2%}"
        if ui.lang == "tr":
            accuracy = "%" + accuracy[:-1].replace(".", ",")
        evidence = (
            f'<p class="mg-model-summary"><strong>{escape(test_run["algorithm"])}</strong>'
            f"<span>{ui.t('15 saniyelik pencere', '15-second window')}</span>"
            f"<span>{ui.t('Test doğruluğu', 'Held-out accuracy')} <strong>{accuracy}</strong></span></p>"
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
            <a class="mg-button mg-secondary" href="{address(ui, "overview")}">{
        ui.t("Araştırmayı keşfet", "Explore the research")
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
      <section class="mg-discover" aria-labelledby="mg-discover-title">
        <h2 id="mg-discover-title">{ui.t("Projeyi keşfet", "Explore the project")}</h2>
        <div class="mg-projects">{sections}</div>
      </section>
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
