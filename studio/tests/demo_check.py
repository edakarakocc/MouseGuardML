"""Product demo acceptance with a real-duration Chrome pointer capture."""

import os
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

URL = os.getenv("MOUSEGUARD_TEST_URL", "http://127.0.0.1:8502")
OUTPUT = Path(
    os.getenv("MOUSEGUARD_QA_DIR", ".venv/studio-qa-v060/presentation/screenshots")
)


def open_demo(page, theme="dark"):
    page.goto(f"{URL}/?page=demo&lang=en&theme={theme}")
    expect(
        page.get_by_role("heading", name="Human or bot?", exact=True)
    ).to_be_visible()
    expect(page.locator(".mg-sidebar")).to_have_count(0)
    frame = page.frame_locator("iframe").first
    expect(frame.get_by_role("button", name="Start test", exact=True)).to_be_visible()
    return frame


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        frame = open_demo(page)
        frame.get_by_role("button", name="Start test", exact=True).click()
        expect(frame.get_by_role("status")).to_have_text(
            "Recording complete.", timeout=18000
        )
        expect(page.get_by_text("At least 20 mouse moves", exact=False)).to_be_visible()
        start = time.monotonic()
        frame.get_by_role("button", name="Restart test").click()
        expect(page.get_by_text("At least 20 mouse moves", exact=False)).to_have_count(
            0
        )
        board = frame.locator(".board")
        initial = board.evaluate("node => node.toDataURL()")
        for _ in range(7):
            target = frame.locator(".demo-target")
            rect = target.bounding_box()
            page.mouse.move(
                rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2, steps=14
            )
            page.mouse.down()
            page.mouse.up()
        expect(frame.get_by_role("status")).to_have_text(
            "Recording complete.", timeout=18000
        )
        assert 14.9 <= time.monotonic() - start <= 19
        assert board.evaluate("node => node.toDataURL()") != initial
        expect(
            page.get_by_role("heading", name="Model prediction", exact=False)
        ).to_be_visible(timeout=15000)
        probabilities = page.locator(".demo-probabilities meter")
        expect(probabilities).to_have_count(3)
        assert (
            abs(
                sum(
                    probabilities.evaluate_all("items => items.map(item => item.value)")
                )
                - 1
            )
            < 1e-9
        )
        expect(page.get_by_text("Eight movement features", exact=True)).to_be_visible()
        page.screenshot(path=OUTPUT / "demo-result-1366x768.png")
        page.set_viewport_size({"width": 1920, "height": 1080})
        expect(probabilities).to_have_count(3)
        page.screenshot(path=OUTPUT / "demo-result-1920x1080.png")
        page.set_viewport_size({"width": 1366, "height": 768})
        frame.get_by_role("button", name="Restart test").click()
        expect(
            page.get_by_role("heading", name="Model prediction", exact=False)
        ).to_have_count(0)
        page.get_by_role("link", name="Home", exact=True).click()
        expect(
            page.get_by_role("heading", name="Every movement has a character.")
        ).to_be_visible()
        page.goto(f"{URL}/?lang=tr&theme=dark")
        expect(
            page.get_by_role("heading", name="Her hareketin bir karakteri vardır.")
        ).to_be_visible()
        page.screenshot(path=OUTPUT / "home-1366x768.png")
        for width, height in ((1920, 1080), (820, 1180), (390, 844)):
            page.set_viewport_size({"width": width, "height": height})
            open_demo(page, "light")
            assert page.locator(".stMain").evaluate(
                "el => el.scrollWidth <= el.clientWidth + 1"
            )
            page.screenshot(path=OUTPUT / f"demo-light-{width}x{height}.png")
        assert not errors, errors
        browser.close()
    print(
        "Demo: insufficient movement, full 15-second capture, model result, restart, navigation, and three responsive widths passed"
    )


if __name__ == "__main__":
    main()
