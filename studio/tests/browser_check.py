"""Run against a local Studio with Phase 1 available. Requires Playwright and Chrome."""

import json
import os
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

URL = os.getenv("MOUSEGUARD_TEST_URL", "http://127.0.0.1:8501")
OUTPUT = Path(os.getenv("MOUSEGUARD_QA_DIR", ".venv/studio-qa"))


def navigate(page, label):
    page.get_by_test_id("stSidebar").get_by_text(label, exact=True).click()
    expect(page.get_by_role("heading", name=label, exact=True)).to_be_visible()


def screenshot(page, name):
    page.screenshot(path=OUTPUT / f"{name}.png", full_page=True, animations="disabled")


def trajectory_checks(page, sent):
    start = time.perf_counter()
    page.get_by_role("button", name="Üç sınıfı karşılaştır").click()
    iframe = page.frame_locator("iframe").first
    expect(iframe.locator(".slot")).to_have_count(3)
    expect(
        iframe.get_by_role("heading", name="Advanced Bot", exact=True)
    ).to_be_visible()
    mounted_ms = (time.perf_counter() - start) * 1000
    expect(iframe.get_by_role("heading", name="Human", exact=True)).to_be_visible()
    expect(
        iframe.get_by_role("heading", name="Moderate Bot", exact=True)
    ).to_be_visible()
    iframe.get_by_label("Oynatma hızı").select_option("10")
    iframe.get_by_role("button", name="Oynat", exact=True).click()
    expect(iframe.get_by_role("button", name="Duraklat")).to_be_visible()
    baseline = len(sent)
    performance = iframe.locator(".board").first.evaluate(
        """() => new Promise(resolve => {
          let start, previous;
          const deltas = [];
          function frame(now) {
            if (start === undefined) start = now;
            if (previous !== undefined) deltas.push(now - previous);
            previous = now;
            if (now - start < 1250) requestAnimationFrame(frame);
            else {
              const sorted = deltas.slice().sort((a, b) => a - b);
              resolve({fps: 1000 * deltas.length / (now - start),
                p95Ms: sorted[Math.floor(sorted.length * .95)]});
            }
          }
          requestAnimationFrame(frame);
        })"""
    )
    performance["websocket_frames_during_playback"] = len(sent) - baseline
    performance["three_trace_mount_ms"] = round(mounted_ms, 1)
    iframe.get_by_role("button", name="Duraklat").click()
    expect(iframe.get_by_role("button", name="Devam et")).to_be_visible()
    slider = iframe.get_by_role("slider", name="Zaman çizelgesi")
    before = float(slider.input_value())
    assert before > 0
    slider.press("End")
    assert float(slider.input_value()) > before
    slider.press("Home")
    assert float(slider.input_value()) == 0
    iframe.get_by_role("button", name="Tam yörünge").click()
    expect(iframe.locator(".board").first).to_have_attribute(
        "data-visible-clicks", "11"
    )
    for mode in ("density", "time", "points", "plain", "speed"):
        iframe.get_by_label("Görünüm").select_option(mode)
    iframe.get_by_role("button", name="Yön").click()
    iframe.get_by_role("button", name="Yakınlaştır").click()
    iframe.get_by_role("button", name="Görünümü sıfırla").click()
    screenshot(page, "03-trajectory-light")
    assert performance["websocket_frames_during_playback"] == 0, performance
    return performance


def live_checks(page):
    iframe = page.frame_locator("iframe").first
    expect(page.get_by_text("Model hazır değil", exact=False)).to_be_visible()
    start = iframe.get_by_role("button", name="Kaydı başlat")
    start.click()
    bounds = iframe.get_by_role("img", name="Canlı fare yörüngesi").bounding_box()
    page.mouse.move(bounds["x"] + 40, bounds["y"] + 55)
    page.mouse.move(bounds["x"] + bounds["width"] * 0.4, bounds["y"] + 130, steps=15)
    page.mouse.click(
        bounds["x"] + bounds["width"] * 0.4, bounds["y"] + 130, button="right"
    )
    check = iframe.get_by_role("checkbox", name="İnsan doğrulama kutucuğu")
    check.click()
    expect(iframe.get_by_role("status")).to_have_text(
        "Kutucuk işaretlendi. Kayıt tamamlandı."
    )
    expect(iframe.locator(".digits")).to_contain_text("L 1 · R 1")
    with page.expect_download() as download:
        iframe.get_by_role("button", name="JSON indir").click()
    payload = json.loads(download.value.path().read_bytes())
    assert payload["schema"] == 1 and payload["points"]
    assert [click[3] for click in payload["clicks"]] == ["right", "left"]
    iframe.get_by_role("button", name="Tekrar oynat").click()
    expect(iframe.get_by_role("heading", name="Kayıt oynatma")).to_be_visible()
    screenshot(page, "04-live-test")
    iframe.get_by_role("button", name="Explorer’a kaydet").click()
    page.get_by_role("button", name="Kaydı Trajectory Explorer’da aç").click()
    expect(
        page.frame_locator("iframe").first.get_by_role(
            "heading", name="Canlı kayıt", exact=True
        )
    ).to_be_visible()
    navigate(page, "Live Test")
    iframe = page.frame_locator("iframe").first
    iframe.get_by_label("Test", exact=True).select_option("session")
    iframe.get_by_role("button", name="Kaydı başlat").click()
    for i in range(1, 5):
        iframe.get_by_role("button", name=f"Hedef {i} / 4").click()
    expect(iframe.get_by_role("status")).to_have_text("Dört hedef tamamlandı.")
    expect(iframe.locator(".digits")).to_contain_text("L 4")


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    expect.set_options(timeout=18_000)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("MOUSEGUARD_BROWSER", "chrome"))
        page = browser.new_page(
            viewport={"width": 1440, "height": 1330}, accept_downloads=True
        )
        page.set_default_timeout(12_000)
        page_errors = []
        sent = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.on(
            "websocket",
            lambda socket: socket.on(
                "framesent", lambda payload: sent.append(len(payload))
            ),
        )
        start = time.perf_counter()
        page.goto(URL, wait_until="domcontentloaded")
        expect(
            page.get_by_role("heading", name="Fare davranışı analiz stüdyosu")
        ).to_be_visible()
        expect(page.get_by_text("150/150", exact=False)).to_be_visible()
        expect(page.locator(".js-plotly-plot")).to_have_count(2)
        overview_ms = (time.perf_counter() - start) * 1000
        screenshot(page, "01-overview-light")

        page.get_by_role("button", name="Veri setini keşfet").click()
        expect(
            page.get_by_role("heading", name="Dataset Explorer", exact=True)
        ).to_be_visible()
        search = page.get_by_role("textbox", name="Oturum, sınıf veya değer ara")
        search.fill("Test Human")
        search.press("Enter")
        expect(page.get_by_text("15 / 150 satır", exact=False)).to_be_visible()
        table = page.get_by_test_id("data-grid-canvas")
        expect(table).to_be_visible()
        table.scroll_into_view_if_needed()
        bounds = table.bounding_box()
        page.mouse.move(bounds["x"] + 16, bounds["y"] + 49)
        page.mouse.click(bounds["x"] + 16, bounds["y"] + 49)
        selected = page.get_by_role(
            "button", name="Seçili oturumu Trajectory Explorer’da aç"
        )
        expect(selected).to_be_visible()
        screenshot(page, "02-dataset-table")
        selected.click()
        expect(
            page.frame_locator("iframe").first.get_by_role(
                "heading", name="Human", exact=True
            )
        ).to_be_visible()
        navigate(page, "Dataset Explorer")
        page.get_by_role("tab", name="İstatistikler").click()
        expect(page.get_by_text("toplam 0 eksik değer", exact=False)).to_be_visible()
        page.get_by_role("tab", name="Dağılımlar").click()
        expect(page.get_by_role("heading", name="Pearson korelasyonu")).to_be_visible()
        expect(page.locator(".js-plotly-plot:visible")).to_have_count(3)
        screenshot(page, "02-dataset")
        navigate(page, "Trajectory Explorer")
        performance = trajectory_checks(page, sent)
        performance["overview_ready_ms"] = round(overview_ms, 1)

        page.get_by_text("Koyu tema", exact=True).click()
        expect(page.frame_locator("iframe").first.locator("html")).to_have_attribute(
            "data-theme", "dark"
        )
        screenshot(page, "03-trajectory-dark")
        navigate(page, "Live Test")
        live_checks(page)
        navigate(page, "Bot Lab")
        iframe = page.frame_locator("iframe").first
        iframe.get_by_label("Yerel senaryo").select_option("click")
        expect(iframe.locator(".board")).to_have_attribute("data-visible-clicks", "1")
        iframe.get_by_label("Yerel senaryo").select_option("line")
        expect(iframe.get_by_text("61 nokta", exact=False)).to_be_visible()
        iframe.get_by_label("Yerel senaryo").select_option("route")
        expect(iframe.locator(".board")).to_have_attribute("data-visible-clicks", "2")
        screenshot(page, "05-bot-lab")
        iframe.get_by_role("button", name="Sentetik kaydı Explorer’a kaydet").click()
        page.get_by_role("button", name="Kaydı Trajectory Explorer’da aç").click()
        page.get_by_role("button", name="Canlı kayıt ve Bot Lab’i karşılaştır").click()
        expect(page.frame_locator("iframe").first.locator(".slot")).to_have_count(2)
        navigate(page, "Model Analytics")
        expect(
            page.get_by_text("Model eğitimi henüz tamamlanmadı", exact=False)
        ).to_be_visible()
        screenshot(page, "06-model")
        navigate(page, "About")
        expect(page.get_by_role("link", name="Veri seti")).to_be_visible()
        screenshot(page, "07-about")
        assert not page_errors, page_errors

        mobile = browser.new_page(
            viewport={"width": 390, "height": 844},
            is_mobile=True,
            has_touch=True,
            device_scale_factor=1,
        )
        mobile.goto(URL)
        expect(
            mobile.get_by_role("heading", name="Fare davranışı analiz stüdyosu")
        ).to_be_visible()
        mobile.get_by_role("button", name="Yörüngeleri incele").click()
        expect(
            mobile.frame_locator("iframe").first.get_by_role(
                "button", name="Oynat", exact=True
            )
        ).to_be_visible()
        assert mobile.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert (
            mobile.frame_locator("iframe")
            .first.locator("body")
            .evaluate("node => node.scrollWidth <= node.clientWidth")
        )
        screenshot(mobile, "08-mobile-trajectory")
        (OUTPUT / "performance.json").write_text(
            json.dumps(performance, indent=2), encoding="utf-8"
        )
        print(f"Browser checks passed. {json.dumps(performance)}")
        browser.close()


if __name__ == "__main__":
    main()
