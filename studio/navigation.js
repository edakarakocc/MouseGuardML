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
})();
