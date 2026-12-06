"""Browser regression for local Canvas playback and the archive-free fallback."""

import os

from playwright.sync_api import expect, sync_playwright

URL = os.getenv("MOUSEGUARD_TEST_URL", "http://127.0.0.1:8502")
PAGES = {
    "landing": (
        "Her hareketin bir karakteri vardır.",
        "Every movement has a character.",
    ),
    "demo": ("İnsan mısın, bot mu?", "Human or bot?"),
    "trajectories": ("Yörünge Analizi", "Trajectory Analysis"),
    "about": ("MouseGuard ML", "MouseGuard ML"),
}


def ready(page, key, lang, theme):
    expect(
        page.get_by_role("heading", name=PAGES[key][lang == "en"], exact=True)
    ).to_be_visible(timeout=15000)
    expect(page.locator(".research-top")).to_have_attribute("data-section", key)
    expect(page.locator(".research-top")).to_have_attribute("data-mode", theme)
    expect(page.get_by_test_id("stApp")).to_have_attribute(
        "data-test-script-state", "notRunning"
    )
    expect(page.get_by_test_id("stException")).to_have_count(0)
    expect(
        page.get_by_test_id("stAlert").filter(
            has_text="This page could not load."
            if lang == "en"
            else "Bu ekran yüklenemedi."
        )
    ).to_have_count(0)
    if key == "demo" or key == "trajectories" and not os.getenv("MOUSEGUARD_QA_NO_RAW"):
        expect(
            page.frame_locator("iframe").first.locator(".board").first
        ).to_be_visible(timeout=15000)
    page.evaluate("document.fonts.ready")


def route(page, key, lang="tr", theme="dark"):
    query = f"lang={lang}&theme={theme}" + (f"&page={key}" if key != "landing" else "")
    page.goto(f"{URL}/?{query}")
    ready(page, key, lang, theme)


def interactions(page, sent):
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

    expect(page.locator(".trace-features tbody tr")).to_have_count(8)
    expect(page.locator(".trace-features th[data-label]")).to_have_count(3)
    return stats


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("MOUSEGUARD_BROWSER", "chrome"))
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        errors, sent = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "websocket",
            lambda socket: socket.on("framesent", lambda frame: sent.append(frame)),
        )
        if os.getenv("MOUSEGUARD_QA_NO_RAW"):
            route(page, "trajectories")
            expect(
                page.get_by_text(
                    "Olay dosyaları veya doğrulanmış segment bağlantıları", exact=False
                )
            ).to_be_visible()
            expect(page.locator("iframe")).to_have_count(0)
            expect(page.get_by_role("button", name="Rastgele örnek")).to_be_disabled()
            route(page, "demo")
            frame = page.frame_locator("iframe").first
            for label in ("Orta bot", "Gelişmiş bot"):
                frame.get_by_role("radio", name=label, exact=True).check()
                expect(
                    frame.get_by_role("button", name="Testi başlat")
                ).to_be_disabled()
                expect(frame.get_by_role("status")).to_contain_text(
                    "Test arşivi bu ortamda kullanılamıyor"
                )
            frame.get_by_role("radio", name="İnsan", exact=True).check()
            expect(frame.get_by_role("button", name="Testi başlat")).to_be_enabled()
            print("Archive-free trajectory fallback and live demo entry passed")
        else:
            print(interactions(page, sent))
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
