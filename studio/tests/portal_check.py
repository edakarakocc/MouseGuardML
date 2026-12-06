"""Chrome acceptance and full-resolution visual QA for the product shell."""

import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

URL = os.getenv("MOUSEGUARD_TEST_URL", "http://127.0.0.1:8502")
OUTPUT = Path(os.getenv("MOUSEGUARD_QA_DIR", ".venv/studio-qa-v060"))
HERO = {
    "tr": "Her hareketin bir karakteri vardır.",
    "en": "Every movement has a character.",
}
DEVELOPERS = ("ilhanbuilds", "edakarakocc")


def ready(page, section):
    expect(page.locator(".research-top")).to_have_attribute("data-section", section)
    expect(page.get_by_test_id("stApp")).to_have_attribute(
        "data-test-script-state", "notRunning"
    )
    expect(page.get_by_test_id("stException")).to_have_count(0)
    page.evaluate("document.fonts.ready")


def shot(page, name, *, full=False):
    if not full:
        page.screenshot(path=OUTPUT / f"{name}.png", animations="disabled")
        return
    bg = page.locator(".stApp").evaluate(
        "node => getComputedStyle(node).backgroundColor"
    )
    expanded = page.add_style_tag(
        content="""
      html, body, #root, .stApp, .stAppViewContainer, .stMain {
        position:relative !important; overflow:visible !important;
        height:auto !important; max-height:none !important; min-height:100vh;
      }
    """
        + f"html, body, .stMain {{ background:{bg} !important; }}"
    )
    try:
        page.screenshot(
            path=OUTPUT / f"{name}.png", full_page=True, animations="disabled"
        )
    finally:
        expanded.evaluate("(node) => node.remove()")


def route(page, theme, lang, target=None):
    page.goto(
        f"{URL}/?lang={lang}&theme={theme}" + (f"&page={target}" if target else "")
    )
    ready(page, "studio" if target else "landing")


def desktop(page):
    page.goto(URL)
    ready(page, "landing")
    expect(page.get_by_role("heading", name=HERO["tr"])).to_be_visible()
    expect(page.locator(".research-top")).to_have_attribute("data-mode", "dark")
    expect(page.locator(".mg-sidebar")).to_have_count(0)
    stats = page.locator(".mg-stats dd")
    expect(stats).to_have_text(["265", "51.926", "7", "8"])
    canvas = page.locator(".mg-hero-canvas")
    page.wait_for_function("document.querySelector('.mg-hero-canvas').width > 300")
    first = canvas.evaluate("(canvas) => canvas.toDataURL()")
    page.wait_for_function(
        "(previous) => document.querySelector('.mg-hero-canvas').toDataURL() !== previous",
        arg=first,
    )
    page.emulate_media(reduced_motion="reduce")
    page.wait_for_function("""async () => {
      const canvas = document.querySelector(".mg-hero-canvas");
      const before = canvas.toDataURL();
      await new Promise(resolve => setTimeout(resolve,80));
      return before === canvas.toDataURL();
    }""")
    page.get_by_role("link", name="Araştırmayı keşfet", exact=True).click()
    ready(page, "studio")
    sidebar = page.get_by_role("navigation", name="Stüdyo sayfaları")
    expect(sidebar.get_by_role("link")).to_have_count(8)
    expect(sidebar.get_by_role("link", name="Genel Bakış")).to_have_attribute(
        "aria-current", "page"
    )
    control = page.get_by_role("button", name="Kenar menüyü değiştir")
    expect(control).to_have_attribute("aria-expanded", "true")
    control.click()
    expect(sidebar).to_be_hidden()
    control.click()
    expect(sidebar).to_be_visible()
    page.evaluate("window.portalNavigationCheck = 'stay-in-session'")
    sidebar.get_by_role("link", name="Veri Setleri").click()
    expect(page.get_by_role("heading", name="Veri Setleri", exact=True)).to_be_visible()
    assert page.evaluate("window.portalNavigationCheck") == "stay-in-session"
    sidebar.get_by_role("link", name="Yörünge Analizi").click()
    expect(page.frame_locator("iframe").first.locator(".slot")).to_have_count(3)
    page.get_by_role("link", name="MouseGuard ML", exact=True).click()
    ready(page, "landing")
    page.get_by_role("link", name="Modeli dene", exact=True).click()
    ready(page, "demo")
    expect(
        page.frame_locator("iframe").first.get_by_role("button", name="Testi başlat")
    ).to_be_visible()
    expect(page.locator(".mg-sidebar")).to_have_count(0)
    expect(page.get_by_role("link", name="Sunum modu")).to_have_count(0)
    expect(
        page.locator(".research-top").get_by_role("button", name="Tam ekran")
    ).to_have_count(0)


def handset(browser):
    page = browser.new_page(
        viewport={"width": 390, "height": 844},
        is_mobile=True,
        has_touch=True,
        device_scale_factor=1,
        reduced_motion="reduce",
    )
    route(page, "dark", "tr")
    shot(page, "landing-dark-390x844")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    route(page, "dark", "tr", "about")
    check_developer_links(page.locator(".research-people"))
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    shot(page, "about-dark-390x844", full=True)
    route(page, "dark", "tr", "datasets")
    visible_class_labels(page, "İnsan")
    table = page.frame_locator("iframe").first
    expect(table.locator("tbody td:visible")).to_have_count(20)
    table.locator(".mg-row-link").first.tap()
    expect(table.locator(".mg-record-values dd:visible")).to_have_count(8)
    shot(page, "dataset-record-dark-390x844", full=True)
    nav = page.get_by_role("navigation", name="Stüdyo sayfaları")
    expect(nav).to_be_hidden()
    control = page.get_by_role("button", name="Kenar menüyü değiştir")
    control.tap()
    expect(nav).to_be_visible()
    expect(control).to_have_attribute("aria-expanded", "true")
    shot(page, "studio-mobile-sidebar-390x844")
    page.keyboard.press("Tab")
    expect(nav.get_by_role("link", name="Yörünge Analizi")).to_be_focused()
    page.keyboard.press("Escape")
    expect(nav).to_be_hidden()
    expect(control).to_be_focused()
    control.tap()
    nav.get_by_role("link", name="Bot Laboratuvarı").tap()
    expect(
        page.get_by_role("heading", name="Bot Laboratuvarı", exact=True)
    ).to_be_visible()
    expect(nav).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    route(page, "light", "en", "datasets")
    visible_class_labels(page, "Human")
    page.close()


def visible_class_labels(page, first_label):
    select = page.locator(".st-key-selected-classes")
    tag = select.get_by_role("button", name=first_label, exact=True)
    expect(tag).to_have_text(first_label)
    assert tag.evaluate(
        "e => e.clientWidth >= e.scrollWidth && e.getBoundingClientRect().right <= innerWidth"
    )


def check_developer_links(section):
    for handle in DEVELOPERS:
        expect(
            section.locator(f'a[href="https://github.com/{handle}"]')
        ).to_be_visible()
        expect(
            section.locator(f'a[href="https://{handle}.github.io/"]')
        ).to_be_visible()


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("MOUSEGUARD_BROWSER", "chrome"))
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        desktop(page)
        desktop_widths = [(1366, 768), (1920, 1080)]
        for theme, lang in (("dark", "tr"), ("light", "en")):
            for width, height in desktop_widths:
                page.set_viewport_size({"width": width, "height": height})
                route(page, theme, lang)
                expect(page.get_by_role("heading", name=HERO[lang])).to_be_visible()
                check_developer_links(page.locator(".mg-signatures"))
                shot(page, f"landing-{theme}-{width}x{height}")
                if width == 1920:
                    shot(page, f"landing-{theme}-1920-full", full=True)
                route(page, theme, lang, "trajectories")
                expect(
                    page.frame_locator("iframe").first.locator(".slot")
                ).to_have_count(3)
                canvas_right = page.locator("iframe").first.bounding_box()
                assert canvas_right["x"] + canvas_right["width"] <= width, (
                    theme,
                    width,
                    canvas_right,
                )
                boards = page.frame_locator("iframe").first.locator(".board")
                assert boards.count() == 3
                for board in boards.all():
                    bounds = board.bounding_box()
                    assert bounds["y"] + bounds["height"] <= height, (
                        theme,
                        height,
                        bounds,
                    )
                shot(page, f"studio-{theme}-{width}x{height}")
                route(page, theme, lang, "overview")
                expect(page.locator(".research-summary dd")).to_have_count(5)
                expect(page.locator(".split-bar span")).to_have_count(3)
                expect(
                    page.frame_locator("iframe").first.locator(".slot")
                ).to_have_count(3)
                shot(page, f"overview-{theme}-{width}x{height}")
                route(page, theme, lang, "datasets")
                visible_class_labels(page, "İnsan" if lang == "tr" else "Human")
                group = page.locator(".st-key-experiment-controls")
                selected = group.locator('button[kind="segmented_controlActive"]').first
                unselected = group.locator('button[kind="segmented_control"]').first
                assert selected.evaluate(
                    "e => getComputedStyle(e).borderColor"
                ) != unselected.evaluate("e => getComputedStyle(e).borderColor")
                table = page.frame_locator("iframe").first.locator(".mg-feature-table")
                expect(table.locator("tbody td:visible")).to_have_count(100)
                assert table.evaluate("e => e.scrollWidth <= e.clientWidth + 1")
                footer = (
                    page.frame_locator("iframe")
                    .first.locator(".mg-page-footer")
                    .bounding_box()
                )
                assert footer["y"] + footer["height"] <= height, footer
                shot(page, f"datasets-{theme}-{width}x{height}")
                route(page, theme, lang, "about")
                check_developer_links(page.locator(".research-people"))
                for handle in (".eda", ".ilhan"):
                    expect(
                        page.locator(".research-people").locator(handle)
                    ).to_be_visible()
                expect(page.locator(".project-workflow li")).to_have_count(4)
                sources = page.locator(".project-sources")
                expect(sources.get_by_role("link")).to_have_count(5)
                method = sources.get_by_role(
                    "link",
                    name="Metodoloji" if lang == "tr" else "Methodology",
                    exact=True,
                )
                expect(method).to_have_attribute(
                    "href",
                    f"https://github.com/edakarakocc/MouseGuardML/blob/feat/streamlit-studio/studio/METHODOLOGY.md#{lang}",
                )
                expect(method).to_have_attribute("target", "_blank")
                expect(page.get_by_test_id("stExpander")).to_have_count(0)
                bounds = sources.bounding_box()
                assert bounds["y"] + bounds["height"] <= height, bounds
                assert page.locator(".stMain").evaluate(
                    "node => node.scrollHeight <= node.clientHeight + 1"
                )
                shot(page, f"about-{theme}-{width}x{height}")

        page.set_viewport_size({"width": 820, "height": 1180})
        route(page, "light", "en")
        shot(page, "landing-light-820x1180")
        route(page, "light", "en", "datasets")
        expect(page.get_by_role("navigation", name="Studio pages")).to_be_hidden()
        shot(page, "studio-light-820x1180")
        route(page, "dark", "tr")
        page.get_by_role("link", name="İngilizce", exact=True).click()
        expect(page.get_by_role("heading", name=HERO["en"])).to_be_visible()
        page.get_by_role("link", name="Light theme", exact=True).click()
        expect(page.locator(".research-top")).to_have_attribute("data-mode", "light")
        page.goto(URL)
        expect(page.get_by_role("heading", name=HERO["en"])).to_be_visible()
        expect(page.locator(".research-top")).to_have_attribute("data-mode", "light")
        handset(browser)
        assert not errors, errors
        result = {
            "landing_desktop_viewports": desktop_widths,
            "png_count": len(list(OUTPUT.glob("*.png"))),
            "checks": [
                "hero motion",
                "reduced motion",
                "same-session sidebar",
                "mobile drawer",
                "language and theme persistence",
                "live entry",
                "layout width and visible class labels",
            ],
        }
        (OUTPUT / "portal-results.json").write_text(
            json.dumps(result, indent=2), encoding="utf-8"
        )
        print(json.dumps(result))


if __name__ == "__main__":
    main()
