"""Browser acceptance for the research UI. Run with a local Streamlit server."""

import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

URL = os.getenv("MOUSEGUARD_TEST_URL", "http://127.0.0.1:8502")
OUTPUT = Path(os.getenv("MOUSEGUARD_QA_DIR", ".venv/studio-qa-v051/regression"))
PAGES = {
    "overview": ("Genel Bakış", "Overview"),
    "datasets": ("Veri Setleri", "Datasets"),
    "trajectories": ("Yörünge Analizi", "Trajectory Analysis"),
    "segmentation": ("Segmentasyon", "Segmentation"),
    "models": ("Model Karşılaştırma", "Model Comparison"),
    "optimization": ("Bayes Optimizasyonu", "Bayesian Optimization"),
    "live": ("Canlı Tespit", "Live Detection"),
    "lab": ("Bot Laboratuvarı", "Bot Lab"),
    "about": ("MouseGuard ML", "MouseGuard ML"),
}


def route(page, key, lang="tr", theme="dark"):
    page.goto(f"{URL}/?page={key}&lang={lang}&theme={theme}")
    expect(
        page.get_by_role("heading", name=PAGES[key][lang == "en"], exact=True)
    ).to_be_visible(timeout=15000)
    expect(page.locator(".research-top")).to_have_attribute("data-mode", theme)
    has_archive = not os.getenv("MOUSEGUARD_QA_NO_RAW")
    if key == "datasets":
        expect(
            page.frame_locator("iframe").first.locator(".mg-feature-table")
        ).to_be_visible()
    if (
        key in ("live", "lab")
        or has_archive
        and key in ("overview", "trajectories", "segmentation")
    ):
        expect(
            page.frame_locator("iframe").first.locator(".board").first
        ).to_be_visible(timeout=15000)
    expect(page.get_by_test_id("stException")).to_have_count(0)
    expect(
        page.get_by_test_id("stAlert").filter(
            has_text="This page could not load."
            if lang == "en"
            else "Bu ekran yüklenemedi."
        )
    ).to_have_count(0)


def screenshot(page, name):
    expect(page.get_by_test_id("stApp")).to_have_attribute(
        "data-test-script-state", "notRunning"
    )
    background = page.locator(".stApp").evaluate(
        "(element) => getComputedStyle(element).backgroundColor"
    )
    page.evaluate("document.fonts.ready")
    expanded = page.add_style_tag(
        content="""
        html, body, #root, .stApp, .stAppViewContainer, .stMain {
          position: relative !important;
          overflow: visible !important;
          height: auto !important;
          max-height: none !important;
          min-height: 100vh;
        }
    """
        + f"html, body, .stMain {{ background-color: {background} !important; }}"
    )
    try:
        page.screenshot(
            path=OUTPUT / f"{name}.png",
            full_page=True,
            animations="disabled",
            timeout=20000,
        )
    finally:
        expanded.evaluate("(node) => node.remove()")


def interactions(page, sent):
    route(page, "datasets")
    table = page.frame_locator("iframe").first
    expect(table.locator("tbody tr")).to_have_count(10)
    table.get_by_role("button", name="Sonraki sayfa").click()
    expect(
        table.get_by_role("button", name="Satırı incele 11", exact=True)
    ).to_be_visible()
    sort = table.get_by_role("button", name="Hareket sayısı", exact=True)
    sort.press("Enter")
    expect(table.locator("th[aria-sort=ascending]")).to_contain_text("Hareket")
    sort.press("Enter")
    expect(table.locator("th[aria-sort=descending]")).to_contain_text("Hareket")
    search = page.get_by_role("textbox", name="Sınıf, sıra veya özellik değeri ara")
    expect(search).to_have_css("background-color", "rgb(27, 27, 31)")
    search.fill("advanced_bot")
    search.press("Enter")
    expect(table.locator(".mg-page-footer p")).to_have_text("1–10 / 3.127")
    expect(table.locator(".mg-class-tag").first).to_have_text("Gelişmiş bot")
    page.get_by_role("button", name="Gelişmiş bot", exact=True).click()
    expect(page.get_by_role("heading", name="Sonuç yok")).to_be_visible()
    page.get_by_role("button", name="Gelişmiş bot", exact=True).click()
    expect(table.locator("tbody tr")).to_have_count(10)
    page.get_by_role("tab", name="Korelasyon", exact=True).click()
    expect(
        page.get_by_role("tabpanel", name="Korelasyon").locator(".js-plotly-plot")
    ).to_be_visible()
    page.get_by_role("tab", name="Veri tablosu", exact=True).click()
    row = table.locator(".mg-row-link").first
    row_id = row.get_attribute("data-row")
    row.press("Enter")
    expect(table.locator(".mg-record-values dd")).to_have_count(8)
    table.get_by_role("button", name="Satırın yörüngesini aç").click()
    expect(
        page.get_by_role("heading", name="Yörünge Analizi", exact=True)
    ).to_be_visible()
    workbench = page.frame_locator("iframe").first
    advanced = workbench.locator(".slot[data-label=advanced_bot] select")
    expect(advanced).to_have_value(row_id)
    alternatives = advanced.locator("option").evaluate_all(
        "options => options.slice(0, 2).map(el => el.value)"
    )
    other = next(value for value in alternatives if value != row_id)
    advanced.select_option(other)
    expect(advanced).to_have_value(other)
    expect(page.locator("[data-testid='stExpander'] summary").first).to_have_css(
        "background-color", "rgb(27, 27, 31)"
    )
    route(page, "trajectories")
    workbench = page.frame_locator("iframe").first
    expect(workbench.locator(".slot")).to_have_count(3)
    workbench.get_by_role("button", name="Oynat", exact=True).click()
    expect(workbench.get_by_role("button", name="Duraklat")).to_be_visible()
    baseline = len(sent)
    stats = workbench.locator(".board").first.evaluate("""() => new Promise(resolve => {
      const frames = [];
      let start = performance.now(), last = start;
      function draw(now) {
        frames.push(now - last); last = now;
        if (now - start < 1100) requestAnimationFrame(draw);
        else resolve({frames: frames.length, fps: frames.length*1000/(now-start),
                      p95_ms: frames.sort((a,b) => a-b)[Math.floor(frames.length*.95)]});
      }
      requestAnimationFrame(draw);
    })""")
    stats["websocket_frames"] = len(sent) - baseline
    assert stats["websocket_frames"] == 0
    workbench.get_by_role("button", name="Duraklat").click()
    timeline = workbench.get_by_role("slider", name="Zaman çizelgesi")
    workbench.get_by_role("button", name="Başa dön").click()
    expect(timeline).to_have_value("0")
    workbench.get_by_role("button", name="İleri sar").click()
    expect(timeline).to_have_value("5")
    workbench.get_by_role("button", name="Geri sar").click()
    expect(timeline).to_have_value("0")
    timeline.press("End")
    workbench.get_by_label("Görünüm").select_option("density")
    workbench.get_by_role("button", name="Yakınlaştır").click()
    workbench.get_by_role("button", name="Görünümü sıfırla").click()
    workbench.get_by_role("button", name="Tam ekran incele").click()
    inspection = workbench.locator(".shell:is(:fullscreen, .expanded)")
    expect(inspection).to_be_visible()
    workbench.get_by_role("button", name="Tam ekran incele").click()
    expect(inspection).to_have_count(0)
    route(page, "segmentation")
    controls = page.get_by_test_id("stSelectbox")
    first = controls.nth(1).inner_text()
    bar = page.locator(".barlayer .trace.bars").first.locator(".point path").nth(1)
    box = bar.bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    expect(controls.nth(1)).not_to_have_text(first)
    expect(
        page.frame_locator("iframe").first.get_by_role(
            "heading", name="Seçilen segment"
        )
    ).to_be_visible()
    route(page, "live", "en")
    live = page.frame_locator("iframe").first
    live.get_by_role("button", name="Start recording").click()
    target = live.get_by_role("checkbox", name="Human verification checkbox")
    box = live.locator(".capture-field").bounding_box()
    page.mouse.move(box["x"] + 30, box["y"] + 40)
    page.mouse.move(box["x"] + box["width"] * 0.4, box["y"] + 110, steps=20)
    page.mouse.click(box["x"] + box["width"] * 0.4, box["y"] + 110, button="right")
    target.click()
    expect(live.get_by_role("status")).to_have_text(
        "Checkbox selected. Recording complete."
    )
    expect(live.locator(".digits")).to_contain_text("L 1 · R 1")
    with page.expect_download() as download:
        live.get_by_role("button", name="Download JSON").click()
    payload = json.loads(download.value.path().read_bytes())
    assert payload["schema"] == 1 and payload["points"]
    assert [entry[3] for entry in payload["clicks"]] == ["right", "left"]
    live.get_by_role("button", name="Replay", exact=True).click()
    expect(live.get_by_role("heading", name="Recording playback")).to_be_visible()
    live.get_by_role("button", name="Save to analysis").click()
    page.get_by_role("button", name="Open recording in Trajectory Analysis").click()
    expect(
        page.get_by_role("heading", name="Trajectory Analysis", exact=True)
    ).to_be_visible()
    expect(
        page.frame_locator("iframe")
        .nth(1)
        .get_by_role("heading", name="Live recording")
    ).to_be_visible()
    page.get_by_role("navigation", name="Studio pages").get_by_role(
        "link", name="Bot Lab", exact=True
    ).click()
    lab = page.frame_locator("iframe").first
    lab.get_by_label("Local scenario").select_option("click")
    expect(lab.locator(".board")).to_have_attribute("data-visible-clicks", "1")
    lab.get_by_label("Local scenario").select_option("line")
    expect(lab.get_by_text("61 points", exact=False)).to_be_visible()
    lab.get_by_label("Local scenario").select_option("route")
    lab.get_by_role("button", name="Save synthetic trace to analysis").click()
    page.get_by_role("button", name="Open recording in Trajectory Analysis").click()
    expect(page.frame_locator("iframe").nth(1).locator(".slot")).to_have_count(2)
    route(page, "live", "en")
    live = page.frame_locator("iframe").first
    live.get_by_label("Test").select_option("session")
    live.get_by_role("button", name="Start recording").click()
    for i in range(1, 5):
        live.get_by_role("button", name=f"Target {i} / 4").click()
    expect(live.get_by_role("status")).to_have_text("Four targets completed.")
    route(page, "models")
    expect(
        page.get_by_text("Henüz doğrulanmış deney sonucu yok.", exact=False)
    ).to_be_visible()
    route(page, "optimization")
    expect(page.get_by_text("Henüz Optuna sonucu yok.", exact=False)).to_be_visible()
    return stats


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            channel=os.getenv("MOUSEGUARD_BROWSER", "chrome")
        )
        page = browser.new_page(
            viewport={"width": 1366, "height": 768}, accept_downloads=True
        )
        errors = []
        sent = []
        page.on(
            "websocket",
            lambda socket: socket.on(
                "framesent", lambda payload: sent.append(len(payload))
            ),
        )
        page.on("pageerror", lambda error: errors.append(str(error)))
        if os.getenv("MOUSEGUARD_QA_NO_RAW"):
            for key in (
                "overview",
                "datasets",
                "trajectories",
                "segmentation",
                "models",
                "optimization",
                "live",
                "lab",
                "about",
            ):
                route(page, key)
                if key in ("overview", "trajectories", "segmentation"):
                    expect(
                        page.get_by_text("Olay dosyaları", exact=False).first
                    ).to_be_visible()
            print("9 pages without local trajectories")
            return
        stats = interactions(page, sent)
        for theme, locale in (("dark", "tr"), ("light", "en")):
            for key in PAGES:
                route(page, key, locale, theme)
                screenshot(page, f"{theme}-{key}")
        for width, height in ((1920, 1080), (820, 1180), (390, 844)):
            page.set_viewport_size({"width": width, "height": height})
            for key in PAGES:
                route(page, key)
                assert page.evaluate("""() => [...document.querySelectorAll('.stApp, .stMain')]
                    .every(e => e.scrollWidth <= e.clientWidth + 1)"""), (width, key)
                screenshot(page, f"{width}-{key}")
        page.goto(URL)
        expect(page.locator(".research-top")).to_have_attribute("data-language", "tr")
        page.get_by_role("link", name="İngilizce", exact=True).click()
        expect(
            page.get_by_role("heading", name="Every movement has a character.")
        ).to_be_visible()
        expect(page.locator(".research-top")).to_have_attribute("data-language", "en")
        page.get_by_role("link", name="Light theme", exact=True).click()
        expect(page.locator(".research-top")).to_have_attribute("data-mode", "light")
        page.goto(URL)
        expect(page.locator(".research-top")).to_have_attribute("data-mode", "light")
        expect(page.locator(".research-top")).to_have_attribute("data-language", "en")
        assert not errors, errors
        result = {
            "screenshots": 45,
            "viewport_widths": [390, 820, 1366, 1920],
            "playback": stats,
        }
        (OUTPUT / "browser-results.json").write_text(
            json.dumps(result, indent=2), encoding="utf-8"
        )
        print(json.dumps(result))


if __name__ == "__main__":
    main()
