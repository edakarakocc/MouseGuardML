(() => {
  const top = document.querySelector(".research-top");
  if (!top) return;
  const url = new URL(location.href);
  const html = document.documentElement;
  try {
    for (const [key, value, choices] of [
      ["lang", top.dataset.language, ["tr", "en"]],
      ["theme", top.dataset.mode, ["dark", "light"]],
    ]) {
      const storageKey = "mouseguard." + key;
      const previous = localStorage.getItem(storageKey);
      if (url.searchParams.has(key)) localStorage.setItem(storageKey, value);
      else if (choices.includes(previous) && previous !== value) url.searchParams.set(key, previous);
    }
    if (url.href !== location.href) {
      location.replace(url.href);
      return;
    }
  } catch { /* The URL still stores both preferences. */ }

  html.lang = top.dataset.language;
  const icon = document.querySelector("link[rel~='icon']");
  if (icon) icon.href = "data:image/svg+xml;base64," + top.dataset.favicon;
  window.mouseguardNavigation?.abort();
  const controller = new AbortController();
  window.mouseguardNavigation = controller;
  const options = {signal: controller.signal};
  const menu = top.querySelector(".mg-menu-control");
  const rail = document.querySelector(".mg-sidebar");
  const mobile = matchMedia("(max-width:920px)");
  const scrollTop = () => document.querySelector(".stMain")?.scrollTo({top: 0});

  function updateSidebar(state, focus = false) {
    html.dataset.mgSidebar = state;
    const visible = mobile.matches ? state === "open" : state !== "collapsed";
    menu?.setAttribute("aria-expanded", String(visible));
    if (focus && visible) rail?.querySelector("[aria-current]")?.focus();
  }

  if (menu && rail) {
    updateSidebar(mobile.matches ? html.dataset.mgSidebar === "open" ? "open" : "closed"
      : html.dataset.mgSidebar === "collapsed" ? "collapsed" : "expanded");
    mobile.addEventListener("change", () => updateSidebar(mobile.matches ? "closed" : "expanded"), options);
    menu.addEventListener("click", () => {
      if (mobile.matches) updateSidebar(html.dataset.mgSidebar === "open" ? "closed" : "open", true);
      else updateSidebar(html.dataset.mgSidebar === "collapsed" ? "expanded" : "collapsed");
    }, options);
    document.querySelector(".mg-scrim")?.addEventListener("click", () => {
      updateSidebar("closed");
      menu.focus();
    }, options);
    rail.addEventListener("click", event => {
      const link = event.target.closest("a[data-page-index]");
      if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const widgets = document.querySelectorAll(".st-key-research-nav input[type='radio']");
      const input = widgets[Number(link.dataset.pageIndex)];
      if (!input) return;
      event.preventDefault();
      input.click();
      if (mobile.matches) {
        updateSidebar("closed");
        menu.focus();
      }
      scrollTop();
    }, options);
  }

  top.querySelector(".full-control")?.addEventListener("click", async event => {
    const control = event.currentTarget;
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await html.requestFullscreen();
    } catch {
      control.disabled = true;
    }
  }, options);

  document.addEventListener("keydown", event => {
    if (mobile.matches && html.dataset.mgSidebar === "open" && menu && rail) {
      if (event.key === "Escape") {
        updateSidebar("closed");
        menu.focus();
        return;
      }
      if (event.key === "Tab") {
        const targets = [menu, ...rail.querySelectorAll("a[href]")];
        const index = targets.indexOf(document.activeElement);
        const next = index === -1 ? (event.shiftKey ? targets.length - 1 : 0)
          : (index + targets.length + (event.shiftKey ? -1 : 1)) % targets.length;
        event.preventDefault();
        targets[next].focus();
      }
    }
    if (top.dataset.present !== "1" || event.altKey || event.ctrlKey || event.metaKey ||
        event.target.closest("input, select, textarea, button, a, [contenteditable], [role='slider']")) return;
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      const controls = document.querySelectorAll(".st-key-present-controls button");
      const button = controls[event.key === "ArrowLeft" ? 0 : 1];
      if (button && !button.disabled) {
        event.preventDefault();
        button.click();
        scrollTop();
      }
    }
  }, options);
})();
