import {element, button, grid, line, size} from "./player.mjs";
import {color, localFixture, rate} from "./geometry.mjs";

const TARGETS = [[25, 30], [76, 24], [59, 74], [22, 69], [82, 57], [46, 39]];

function fixturePoints(kind, duration, width, height) {
  const {points} = localFixture(kind === "moderate_bot" ? "line" : "route");
  const step = 30;
  const playbackLength = points.at(-1)[2];
  const segmentEnd = ([, , time]) => time * (duration - step) / playbackLength;
  const trace = [];
  let index = 1;
  for (let time = 0; time < duration; time += step) {
    while (index < points.length - 1 && segmentEnd(points[index]) < time) index++;
    const a = points[index - 1], b = points[index];
    const blend = (time - segmentEnd(a)) / (segmentEnd(b) - segmentEnd(a));
    const x = a[0] + (b[0] - a[0]) * blend;
    const y = a[1] + (b[1] - a[1]) * blend;
    trace.push([Math.round(x * width / 560), Math.round(y * height / 280), time]);
  }
  return trace;
}

export function mountDemo(parent, args, publish) {
  const en = args.lang === "en";
  const message = (tr, english) => en ? english : tr;
  const root = element("section", null, "shell product-demo");
  const modePicker = element("fieldset", null, "demo-modes");
  modePicker.append(element("legend", message("Test modu", "Test mode")));
  for (const [key, label] of [
    ["human", message("İnsan", "Human")],
    ["moderate_bot", message("Orta bot", "Moderate bot")],
    ["advanced_bot", message("Gelişmiş bot", "Advanced bot")],
  ]) {
    const option = element("label", label);
    option.dataset.label = key;
    const radio = element("input");
    radio.type = "radio";
    radio.name = "demo-mode";
    radio.value = key;
    radio.checked = key === "human";
    option.prepend(radio);
    modePicker.append(option);
  }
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
  const stop = button(message("Durdur", "Stop test"), () => {
    cancelAnimationFrame(frame);
    end(message("Test durduruldu.", "Test stopped."));
  });
  stop.disabled = true;
  const target = button("", advance, "demo-target");
  target.hidden = true;
  controls.append(start, stop, progress, count);
  field.append(board, target);
  root.append(modePicker, controls, field, status);
  parent.append(root);
  const ctx = board.getContext("2d");
  const events = new AbortController();
  const options = {signal: events.signal};
  let points = [], fixture = [], painted = 0, origin = 0, frame = 0, targetIndex = 0;
  let mode = "human";
  let active = false, fullRedraw = true, dimensions;

  function advance() {
    const [x, y] = TARGETS[targetIndex++ % TARGETS.length];
    target.style.left = x + "%";
    target.style.top = y + "%";
    target.textContent = String(targetIndex);
    target.setAttribute("aria-label", message("Hedef", "Target") + " " + targetIndex);
  }

  function begin() {
    if (active) return;
    publish({action: "clear"});
    points = [];
    targetIndex = 0;
    dimensions = [field.clientWidth, field.clientHeight];
    fixture = mode === "human" ? [] : fixturePoints(mode, args.windowMs, ...dimensions);
    origin = performance.now();
    active = true;
    fullRedraw = true;
    progress.value = 0;
    start.disabled = true;
    stop.disabled = false;
    modePicker.disabled = true;
    target.hidden = mode !== "human";
    if (!target.hidden) advance();
    instruction();
    draw(origin);
  }

  function end(reason) {
    active = false;
    start.disabled = false;
    stop.disabled = true;
    modePicker.disabled = false;
    start.textContent = message("Yeniden başlat", "Restart test");
    target.hidden = true;
    status.textContent = reason || message("Kayıt tamamlandı.", "Recording complete.");
    if (!reason) publish({action: "predict", mode, points});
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
    if (active) {
      while (points.length < fixture.length && fixture[points.length][2] <= now - origin) {
        points.push(fixture[points.length]);
      }
    }
    for (let i = Math.max(1, painted); i < points.length; i++) {
      const [a, b] = [points[i - 1], points[i]].map(([x, y]) => [x * scaleX, y * scaleY]);
      line(ctx, a, b, color(rate(points[i - 1], points[i]), 1.7));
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
    if (!active || mode !== "human" || event.pointerType !== "mouse") return;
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
  modePicker.addEventListener("change", event => {
    mode = event.target.value;
    points = [];
    progress.value = 0;
    count.textContent = "15 s";
    fullRedraw = true;
    start.textContent = message("Testi başlat", "Start test");
    instruction();
    draw(performance.now());
    publish({action: "clear"});
  }, options);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && active) {
      cancelAnimationFrame(frame);
      end(message("Sekme görünür olmaktan çıktı. Testi yeniden başlat.", "The tab was hidden. Restart the test."));
    }
  }, options);
  const observer = new ResizeObserver(() => { if (!active) draw(performance.now()); });
  observer.observe(field);
  function instruction() {
    status.textContent = mode === "human"
      ? message("Hedefleri fareyle seç.", "Select the targets with your mouse.")
      : message("Sentetik senaryo bu alanda çizilir.", "The synthetic scenario is drawn inside this area.");
  }
  instruction();
  return {
    refresh() { fullRedraw = true; if (!active) draw(performance.now()); },
    stop() { observer.disconnect(); events.abort(); cancelAnimationFrame(frame); root.remove(); },
  };
}
