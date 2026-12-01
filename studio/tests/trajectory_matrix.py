"""Exercise the 21 published experiment/split combinations in Chromium."""

import json
import os
import re
from pathlib import Path

from browser_check import route
from playwright.sync_api import expect, sync_playwright

EXPERIMENTS = {
    "Tam oturum": "v1_full_session",
    "2 sn": "v2_window_2s",
    "5 sn": "v3_window_5s",
    "10 sn": "v4_window_10s",
    "15 sn": "v5_window_15s",
    "30 sn": "v6_window_30s",
    "Tıklama": "v7_click_based",
}
SPLITS = {"Eğitim": "train", "Doğrulama": "validation", "Test": "test"}
CLASSES = ("human", "moderate_bot", "advanced_bot")
OUTPUT = Path(os.getenv("MOUSEGUARD_QA_DIR", ".venv/studio-qa-v051"))


def configure(page, experiment, split):
    for label in (experiment, split):
        control = page.locator(".st-key-experiment-controls").get_by_role(
            "button", name=label, exact=True
        )
        if control.get_attribute("kind") != "segmented_controlActive":
            control.click()
        expect(control).to_have_attribute("kind", "segmented_controlActive")
        expect(page.get_by_test_id("stApp")).to_have_attribute(
            "data-test-script-state", "notRunning"
        )
    assert_healthy(page)


def assert_healthy(page):
    expect(page.get_by_test_id("stException")).to_have_count(0)
    expect(page.get_by_text("Bu ekran yüklenemedi.", exact=False)).to_have_count(0)


def trace_panel(player, label):
    return player.locator(f".slot[data-label={label}] select")


def active_canvas(page, experiment, split):
    frame = page.frame_locator("iframe").first
    variant, partition = EXPERIMENTS[experiment], SPLITS[split]
    expect(frame.locator("#app")).to_have_attribute(
        "data-view-identity", re.compile(f"{variant}.*{partition}")
    )
    return frame


def check_trajectory(page, experiment, split):
    route(page, "trajectories")
    configure(page, experiment, split)
    player = active_canvas(page, experiment, split)
    expect(player.locator(".slot")).to_have_count(3)
    for label in CLASSES:
        select = trace_panel(player, label)
        expect(select).to_be_visible()
        selected = select.input_value()
        other = next(
            value
            for value in select.locator("option").evaluate_all(
                "nodes => nodes.slice(0, 2).map(node => node.value)"
            )
            if value != selected
        )
        old_board = player.locator(f".slot[data-label={label}] .board").element_handle()
        select.select_option(other)
        old_board.wait_for_element_state("hidden")
        expect(select).to_have_value(other)
        expect(player.locator(f".slot[data-label={label}] .board")).to_be_visible()
        assert_healthy(page)

    slider = player.get_by_role("slider", name="Zaman çizelgesi")
    duration = float(slider.get_attribute("max"))
    assert duration > 0
    slider.press("Home")
    expect(slider).to_have_value("0")
    speed = player.get_by_label("Oynatma hızı")
    speed.select_option("0.5")
    expect(speed).to_have_value("0.5")
    player.get_by_role("button", name="Oynat", exact=True).click()
    expect(slider).not_to_have_value("0")
    player.get_by_role("button", name="Duraklat", exact=True).click()
    expect(player.get_by_role("button", name="Devam et", exact=True)).to_be_visible()
    paused_at = slider.input_value()
    slider.evaluate(
        "() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
    )
    expect(slider).to_have_value(paused_at)
    slider.press("End")
    assert abs(float(slider.input_value()) - duration) <= 0.001

    board = player.locator(".board").first
    unchanged = board.evaluate("node => node.toDataURL()")
    player.get_by_role("button", name="Yakınlaştır", exact=True).click()
    assert board.evaluate("node => node.toDataURL()") != unchanged
    player.get_by_role("button", name="Görünümü sıfırla", exact=True).click()
    assert board.evaluate("node => node.toDataURL()") == unchanged
    view = player.get_by_label("Görünüm")
    for mode in ("plain", "time", "points", "density", "speed"):
        view.select_option(mode)
        expect(view).to_have_value(mode)
    arrows = player.get_by_role("button", name="Yön", exact=True)
    arrows.click()
    expect(arrows).to_have_attribute("aria-pressed", "true")


def check_dataset_link(page, experiment, split):
    route(page, "datasets")
    configure(page, experiment, split)
    table = active_canvas(page, experiment, split)
    row = table.locator("tbody tr").first
    row_button = row.locator(".mg-row-link")
    record = row_button.get_attribute("data-row")
    label = row.locator(".mg-class-tag").get_attribute("data-class")
    row_button.click()
    table.get_by_role("button", name="Satırın yörüngesini aç").click()
    expect(
        page.get_by_role("heading", name="Yörünge Analizi", exact=True)
    ).to_be_visible()
    expect(page).to_have_url(re.compile(r"page=trajectories"))
    for selection in (experiment, split):
        expect(
            page.locator(".st-key-experiment-controls").get_by_role(
                "button", name=selection, exact=True
            )
        ).to_have_attribute("kind", "segmented_controlActive")
    player = active_canvas(page, experiment, split)
    expect(player.locator(".slot")).to_have_count(3)
    expect(trace_panel(player, label)).to_have_value(record)
    assert_healthy(page)


def check_segmentation(page, experiment, split):
    route(page, "segmentation")
    configure(page, experiment, split)
    player = active_canvas(page, experiment, split)
    expect(
        player.get_by_role("heading", name="Özgün oturum", exact=True)
    ).to_be_visible()
    if experiment != "Tam oturum":
        expect(page.locator(".js-plotly-plot").first).to_be_visible()
        # An accepted window is shown when the default session has one.
        if page.get_by_test_id("stSelectbox").count() == 2:
            expect(
                player.get_by_role("heading", name="Seçilen segment", exact=True)
            ).to_be_visible()
    assert_healthy(page)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("MOUSEGUARD_BROWSER", "chrome"))
        page = browser.new_page(viewport={"width": 1366, "height": 768})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        for experiment in EXPERIMENTS:
            for split in SPLITS:
                start = len(errors)
                result = {"experiment": experiment, "split": split}
                try:
                    check_trajectory(page, experiment, split)
                    result["trajectory"] = "passed"
                    check_dataset_link(page, experiment, split)
                    result["dataset_link"] = "passed"
                    check_segmentation(page, experiment, split)
                    result["segmentation"] = "passed"
                    assert len(errors) == start, errors[start:]
                    result["status"] = "passed"
                except Exception as error:
                    result.update(status="failed", error=str(error))
                results.append(result)
                detail = result.get("error", "").splitlines()
                print(
                    f"{experiment} / {split}: {result['status']} {' '.join(detail[:2])}",
                    flush=True,
                )
        browser.close()
    (OUTPUT / "trajectory-matrix.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    assert len(results) == 21 and all(row["status"] == "passed" for row in results)


if __name__ == "__main__":
    main()
