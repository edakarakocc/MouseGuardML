(() => {
  const top = document.querySelector(".research-top");
  if (!top) return;
  const locationUrl = new URL(location.href);
  try {
    for (const [key, value] of [["lang", top.dataset.language], ["theme", top.dataset.mode]]) {
      const storageKey = "mouseguard." + key;
      const previous = localStorage.getItem(storageKey);
      if (locationUrl.searchParams.has(key)) localStorage.setItem(storageKey, value);
      else if (previous && previous !== value && ["en", "tr", "dark", "light"].includes(previous)) {
        locationUrl.searchParams.set(key, previous);
      }
    }
    if (locationUrl.href !== location.href) {
      location.replace(locationUrl.href);
      return;
    }
  } catch { /* The URL still preserves both preferences. */ }
  document.documentElement.lang = top.dataset.language;
  const icon = document.querySelector("link[rel~='icon']");
  if (icon) icon.href = "data:image/svg+xml;base64," + top.dataset.favicon;
  if (window.mouseguardNavigation) window.mouseguardNavigation.abort();
  const controller = new AbortController();
  window.mouseguardNavigation = controller;
  const options = {signal: controller.signal};
  top.querySelector(".full-control").addEventListener("click", async event => {
    const control = event.currentTarget;
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await document.documentElement.requestFullscreen();
    } catch {
      control.disabled = true;
    }
  }, options);
  document.addEventListener("keydown", event => {
    if (top.dataset.present !== "1" || event.altKey || event.ctrlKey || event.metaKey ||
        event.target.closest("input, select, textarea, button, a, [contenteditable], [role='slider']")) return;
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      const controls = document.querySelectorAll(".st-key-present-controls button");
      const button = controls[event.key === "ArrowLeft" ? 0 : 1];
      if (button && !button.disabled) {
        event.preventDefault();
        button.click();
        window.scrollTo(0, 0);
      }
    }
  }, options);
})();
