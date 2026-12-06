"""Chrome acceptance and native-resolution captures for the shared product shell."""

import os
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from playwright.sync_api import expect, sync_playwright

from browser_check import PAGES, URL, ready, route

OUTPUT = Path(os.getenv("MOUSEGUARD_QA_DIR", ".venv/studio-qa-v070/portal"))
LINKS = {
    "tr": ("Ana Sayfa", "Canlı Demo", "Yörünge Analizi", "Proje Hakkında"),
    "en": ("Home", "Live Demo", "Trajectory Analysis", "About"),
}
LEGACY = {
    "overview": "trajectories",
    "datasets": "trajectories",
    "segmentation": "trajectories",
    "models": "about",
    "optimization": "about",
    "live": "demo",
    "lab": "demo",
    "invalid": "landing",
}
VIEWPORTS = ((1366, 768), (1920, 1080), (820, 1180), (390, 844))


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


def navigation(page, key, lang):
    nav = page.locator(".mg-product-nav")
    links = nav.get_by_role("link")
    expect(links).to_have_text(list(LINKS[lang]))
    expect(nav.locator('[aria-current="page"]')).to_have_text(
        LINKS[lang][list(PAGES).index(key)]
    )
    expect(page.locator(".mg-sidebar")).to_have_count(0)
    for link in links.all():
        box = link.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= page.viewport_size["width"]
    assert page.locator(".stMain").evaluate(
        "node => node.scrollWidth <= node.clientWidth + 1"
    )


def hero_motion(page):
    page.goto(URL)
    ready(page, "landing", "tr", "dark")
    expect(page.locator(".mg-stats dd")).to_have_text(["265", "51.926", "7", "8"])
    expect(page.locator(".mg-model-summary")).to_contain_text("%99,73")
    expect(page.locator(".mg-model-summary")).to_contain_text("%99,55")
    canvas = page.locator(".mg-hero-canvas")
    page.wait_for_function("document.querySelector('.mg-hero-canvas').width > 300")
    first = canvas.evaluate("node => node.toDataURL()")
    page.wait_for_function(
        "(previous) => document.querySelector('.mg-hero-canvas').toDataURL() !== previous",
        arg=first,
    )
    page.emulate_media(reduced_motion="reduce")
    page.wait_for_function("""async () => {
      const canvas = document.querySelector(".mg-hero-canvas");
      const before = canvas.toDataURL();
      await new Promise(resolve => setTimeout(resolve, 120));
      return before === canvas.toDataURL();
    }""")
    page.get_by_role("link", name="Yörüngeleri incele", exact=True).click()
    ready(page, "trajectories", "tr", "dark")
    page.locator(".mg-product-nav").get_by_role("link", name="Canlı Demo").click()
    ready(page, "demo", "tr", "dark")


def developer_links(page, key, lang):
    for handle in ("ilhanbuilds", "edakarakocc"):
        expect(
            page.locator(f'.developer-links a[href="https://github.com/{handle}"]')
        ).to_have_attribute("target", "_blank")
        expect(
            page.locator(f'.developer-links a[href="https://{handle}.github.io/"]')
        ).to_have_attribute("target", "_blank")
    if key == "about":
        expect(
            page.get_by_role(
                "link", name="Metodoloji" if lang == "tr" else "Methodology"
            )
        ).to_have_attribute(
            "href",
            f"https://github.com/edakarakocc/MouseGuardML/blob/feat/streamlit-studio/studio/METHODOLOGY.md#{lang}",
        )
        expect(
            page.get_by_role(
                "link", name="Metodoloji" if lang == "tr" else "Methodology"
            )
        ).to_have_attribute("target", "_blank")
        expect(page.locator("details")).to_have_count(0)
        expect(page.locator(".project-workflow small")).to_have_text(
            ["Hazır" if lang == "tr" else "Ready"] * 4
        )


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("MOUSEGUARD_BROWSER", "chrome"))
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        hero_motion(page)
        for old, target in LEGACY.items():
            page.goto(f"{URL}/?page={old}&lang=tr&theme=dark")
            ready(page, target, "tr", "dark")
            final_page = [] if target == "landing" else [target]
            assert parse_qs(urlparse(page.url).query).get("page", []) == final_page
        route(page, "about")
        page.locator(".mg-language").click()
        ready(page, "about", "en", "dark")
        page.locator(".mg-theme").click()
        ready(page, "about", "en", "light")
        page.goto(URL)
        ready(page, "landing", "en", "light")

        for width, height in VIEWPORTS:
            page.set_viewport_size({"width": width, "height": height})
            for lang, theme in (("tr", "dark"), ("en", "light")):
                for key in PAGES:
                    route(page, key, lang, theme)
                    navigation(page, key, lang)
                    if key in ("landing", "about"):
                        developer_links(page, key, lang)
                    shot(page, f"{key}-{lang}-{theme}-{width}x{height}")
                    if key == "trajectories" and theme == "dark":
                        shot(
                            page,
                            f"{key}-{lang}-{theme}-{width}x{height}-full",
                            full=True,
                        )
        assert not errors, errors
        browser.close()
    print(
        "Four pages, shared navigation, 8 legacy routes, developer links, 2 languages, 2 themes, 4 viewports and 36 PNGs passed"
    )


if __name__ == "__main__":
    main()
