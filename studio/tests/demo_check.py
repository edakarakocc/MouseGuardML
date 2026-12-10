"""Chrome regression for all demo inputs and model output."""

import json
import os
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from browser_check import route
from inference import capture_features, predict
from research import CLASSES

OUTPUT = Path(os.getenv("MOUSEGUARD_QA_DIR", ".venv/studio-qa-v071/demo"))
VIEWPORTS = ((1366, 768), (1920, 1080), (820, 1180), (390, 844))


def model_result(page, *, source, points):
    panel = page.locator(".demo-results")
    expect(panel.locator(".demo-source")).to_contain_text(source, timeout=15000)
    expect(panel.locator(".demo-measurements dd")).to_have_count(8)
    expect(panel.locator(".demo-probabilities dt")).to_have_text(
        [labels[1] for labels in CLASSES.values()]
    )
    assert not page.locator("details").count()
    probabilities = panel.locator("meter").evaluate_all(
        "nodes => Object.fromEntries(nodes.map(node => [node.closest('[data-label]').dataset.label, node.value]))"
    )
    assert abs(sum(probabilities.values()) - 1) < 1e-9
    label = panel.locator("h2 span").get_attribute("data-label")
    features = capture_features(points).iloc[0].to_dict()
    expected_label, expected = predict(features)
    assert label == expected_label and probabilities == expected
    return {"prediction": label, "probabilities": probabilities}


def run_test(page, frame, *, restart=False, bot=False, pointer=False):
    button = frame.get_by_role(
        "button", name="Restart test" if restart else "Start test", exact=True
    )
    result_panel = page.locator(".demo-results")
    expect(result_panel).to_be_visible()
    bounds = result_panel.bounding_box()
    started = time.monotonic()
    button.click()
    board = frame.locator(".board")
    initial = board.evaluate("node => node.toDataURL()")
    if bot:
        expect(frame.get_by_role("status")).to_have_text(
            "Playing with original timing."
        )
        expect(frame.locator("progress")).to_have_attribute("max", "15000")
    if pointer:
        for _ in range(7):
            target = frame.locator(".demo-target")
            rect = target.bounding_box()
            page.mouse.move(
                rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2, steps=14
            )
            page.mouse.down()
            page.mouse.up()
    expect(frame.get_by_role("status")).to_have_text(
        "Playback complete." if bot else "Recording complete.", timeout=20000
    )
    assert 14.9 <= time.monotonic() - started <= 21
    if pointer or bot:
        assert board.evaluate("node => node.toDataURL()") != initial
    return bounds


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("MOUSEGUARD_BROWSER", "chrome"))
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script("""window.addEventListener("message", event => {
          const payload = event.data?.value;
          if (payload?.action === "predict") window.demoPayload = payload;
          const playback = event.data?.type === "streamlit:render" && event.data.args?.playback;
          if (playback?.points) window.demoArchive = playback;
        });""")
        route(page, "demo", "en", "dark")
        frame = page.frame_locator("iframe").first
        frame.get_by_role("button", name="Start test", exact=True).click()
        expect(frame.get_by_role("status")).to_have_text(
            "Recording complete.", timeout=18000
        )
        expect(page.get_by_text("At least 20 mouse moves", exact=False)).to_be_visible()
        before = run_test(page, frame, restart=True, pointer=True)
        report = {
            "human": model_result(
                page,
                source="Live mouse recording",
                points=page.evaluate("window.demoPayload.points"),
            )
        }
        after = page.locator(".demo-results").bounding_box()
        assert abs(before["y"] - after["y"]) < 2 and abs(before["x"] - after["x"]) < 2
        for width, height in VIEWPORTS:
            page.set_viewport_size({"width": width, "height": height})
            expect(page.locator(".demo-probabilities meter")).to_have_count(3)
            page.screenshot(path=OUTPUT / f"demo-result-{width}x{height}.png")
        page.set_viewport_size({"width": 1366, "height": 768})
        frame.get_by_role("button", name="Restart test").click()
        expect(page.locator(".demo-probabilities meter")).to_have_count(0)
        frame.get_by_role("button", name="Stop test").click()
        expect(frame.get_by_role("status")).to_have_text("Test stopped.")
        expect(page.locator(".demo-probabilities meter")).to_have_count(0)
        board = frame.locator(".board")
        for mode in ("moderate_bot", "advanced_bot"):
            label = CLASSES[mode][1]
            frame.get_by_role("radio", name=label, exact=True).check()
            expect(frame.locator(".demo-input-source")).to_have_text(
                "Labelled test record"
            )
            if os.getenv("MOUSEGUARD_QA_NO_RAW"):
                expect(frame.get_by_role("button", name="Start test")).to_be_disabled()
                expect(frame.get_by_role("status")).to_have_text(
                    "The verified Test archive is unavailable here."
                )
                continue
            run_test(page, frame, bot=True)
            played = board.evaluate(
                "node => node.ownerDocument.defaultView.demoArchive"
            )
            report[mode] = model_result(
                page, source="Labelled test record", points=played["points"]
            )
            outcome = "Match" if report[mode]["prediction"] == mode else "Mismatch"
            expect(page.locator(".demo-source")).to_have_text(
                f"Labelled test record · Actual class {label} · {outcome}"
            )
            page.screenshot(path=OUTPUT / f"demo-{mode}-1366x768.png")
            if mode == "moderate_bot":
                frame.get_by_role("button", name="Restart test").click()
                expect(frame.get_by_role("status")).to_have_text(
                    "Playing with original timing."
                )
                next_play = board.evaluate(
                    "node => node.ownerDocument.defaultView.demoArchive"
                )
                assert (
                    played["request"] != next_play["request"]
                    and played["points"] != next_play["points"]
                )
                frame.get_by_role("button", name="Stop test").click()
                expect(frame.get_by_role("status")).to_have_text("Test stopped.")
                expect(page.locator(".demo-probabilities meter")).to_have_count(0)
        expect(page.get_by_role("combobox")).to_have_count(0)
        assert not errors, errors
        browser.close()
    (OUTPUT / "demo-verification.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(
        "Live input, real model probabilities, insufficient movement, stop, restart, responsive results",
        flush=True,
    )
    if "moderate_bot" in report:
        print(
            "Both archive modes, original 15-second playback, real model comparison and no consecutive repeat",
            flush=True,
        )


if __name__ == "__main__":
    main()
