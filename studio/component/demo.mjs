import {element, button, grid, line, size} from "./player.mjs";

const TARGETS = [[25, 30], [76, 24], [59, 74], [22, 69], [82, 57], [46, 39]];

export function mountDemo(parent, args, publish) {
  const en = args.lang === "en";
  const message = (tr, english) => en ? english : tr;
  const root = element("section", null, "shell product-demo");
  const controls = element("div", null, "demo-controls");
  const field = element("div", null, "demo-field");
  const board = element("canvas", null, "board");
  board.setAttribute("role", "img");
  board.setAttribute("aria-label", message("Fare yörüngesi", "Mouse trajectory"));
  const status = element("p", null, "note");
  status.setAttribute("role", "status");
  const count = element("output", "15 s", "demo-count");
  count.setAttribute("aria-hidden", "true");
  const progress = element("progress");
  progress.max = args.windowMs;
  progress.value = 0;
  progress.setAttribute("aria-label", message("Test ilerlemesi", "Test progress"));
  const start = button(message("Testi başlat", "Start test"), begin, "primary");
  const target = button("", advance, "demo-target");
  target.hidden = true;
  controls.append(start, progress, count);
  field.append(board, target);
  root.append(controls, field, status);
  parent.append(root);
  const ctx = board.getContext("2d");
  const events = new AbortController();
  const options = {signal: events.signal};
  let points = [], painted = 0, origin = 0, frame = 0, targetIndex = 0;
  let active = false, fullRedraw = true, dimensions;

  function advance() {
    const [x, y] = TARGETS[targetIndex++ % TARGETS.length];
    target.style.left = x + "%";
    target.style.top = y + "%";
    target.textContent = String(targetIndex);
    target.setAttribute("aria-label", message("Hedef", "Target") + " " + targetIndex);
  }

  function begin() {
    if (points.length || progress.value) publish({action: "clear"});
    points = [];
    targetIndex = 0;
    dimensions = [field.clientWidth, field.clientHeight];
    origin = performance.now();
    active = true;
    fullRedraw = true;
    progress.value = 0;
    start.disabled = true;
    target.hidden = false;
    advance();
    status.textContent = message("Hedefleri fareyle takip et.", "Follow the targets with your mouse.");
    draw(origin);
  }

  function end(reason) {
    active = false;
    start.disabled = false;
    start.textContent = message("Yeniden başlat", "Restart test");
    target.hidden = true;
    status.textContent = reason || message("Kayıt tamamlandı.", "Recording complete.");
    if (!reason) publish({action: "predict", points});
  }

  function draw(now) {
    frame = 0;
    if (size(board) || fullRedraw) {
      grid(ctx, board.width, board.height);
      painted = 0;
      fullRedraw = false;
    }
    const scaleX = board.width / (dimensions?.[0] || 1);
    const scaleY = board.height / (dimensions?.[1] || 1);
    const color = getComputedStyle(document.documentElement).getPropertyValue("--focus").trim();
    for (let i = Math.max(1, painted); i < points.length; i++) {
      const [a, b] = [points[i - 1], points[i]].map(([x, y]) => [x * scaleX, y * scaleY]);
      line(ctx, a, b, color);
    }
    painted = points.length;
    if (!active) return;
    if (field.clientWidth !== dimensions[0] || field.clientHeight !== dimensions[1]) {
      end(message("Kayıt alanı değişti. Testi yeniden başlat.", "The capture area changed. Restart the test."));
      return;
    }
    progress.value = Math.min(args.windowMs, now - origin);
    count.textContent = Math.ceil((args.windowMs - progress.value) / 1000) + " s";
    if (progress.value === args.windowMs) end();
    else frame = requestAnimationFrame(draw);
  }

  field.addEventListener("pointermove", event => {
    if (!active || event.pointerType !== "mouse") return;
    const time = Math.floor(event.timeStamp - origin);
    if (time < 0 || time >= args.windowMs || time < (points.at(-1)?.[2] ?? 0)) return;
    const bounds = field.getBoundingClientRect();
    if (points.length === 20_000) {
      cancelAnimationFrame(frame);
      end(message("Hareket sınırı aşıldı. Testi yeniden başlat.", "Movement limit exceeded. Restart the test."));
      return;
    }
    points.push([Math.round(event.clientX - bounds.left), Math.round(event.clientY - bounds.top), time]);
  }, options);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && active) {
      cancelAnimationFrame(frame);
      end(message("Sekme görünür olmaktan çıktı. Testi yeniden başlat.", "The tab was hidden. Restart the test."));
    }
  }, options);
  const observer = new ResizeObserver(() => { if (!active) draw(performance.now()); });
  observer.observe(field);
  status.textContent = message("Başlat ve 15 saniye boyunca fareyle hedefleri seç.",
                               "Start and select targets with your mouse for 15 seconds.");
  return {
    refresh() { fullRedraw = true; if (!active) draw(performance.now()); },
    stop() { observer.disconnect(); events.abort(); cancelAnimationFrame(frame); root.remove(); },
  };
}
