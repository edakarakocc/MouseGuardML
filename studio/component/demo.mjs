import {element, button, dot, grid, line, size} from "./player.mjs";
import {color, lastAt, prepare, rate} from "./geometry.mjs";

const TARGETS = [[25, 30], [76, 24], [59, 74], [22, 69], [82, 57], [46, 39]];

function requestId() {
  return Array.from(crypto.getRandomValues(new Uint32Array(4)), value =>
    value.toString(16).padStart(8, "0")).join("");
}

function archiveProjection(bounds, width, height) {
  const [left, top, right, bottom] = bounds;
  const scale = Math.min((width - 40) / Math.max(1, right - left),
                         (height - 40) / Math.max(1, bottom - top));
  return ([x, y]) => [
    width / 2 + (x - (left + right) / 2) * scale,
    height / 2 + (y - (top + bottom) / 2) * scale,
  ];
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
  const footer = element("div", null, "demo-meta");
  const source = element("p", null, "demo-input-source");
  const status = element("p", null, "note");
  status.setAttribute("role", "status");
  footer.append(source, status);
  const count = element("output", null, "demo-count");
  count.setAttribute("aria-hidden", "true");
  const progress = element("progress");
  progress.max = args.windowMs;
  progress.value = 0;
  progress.setAttribute("aria-label", message("Test ilerlemesi", "Test progress"));
  const start = button(message("Testi başlat", "Start test"), begin, "primary");
  const stop = button(message("Durdur", "Stop test"), () => {
    end(message("Test durduruldu.", "Test stopped."));
  });
  const target = button("", advance, "demo-target");
  target.hidden = true;
  controls.append(start, stop, progress, count);
  field.append(board, target);
  root.append(modePicker, controls, field, footer);
  parent.append(root);

  const ctx = board.getContext("2d");
  const events = new AbortController();
  const options = {signal: events.signal};
  let points = [], archive = null, painted = 0, origin = 0, frame = 0, targetIndex = 0;
  let mode = "human", phase = "idle", pending = null, dimensions;
  let available = args.archiveModes;
  let fullRedraw = true;

  const isHuman = () => mode === "human";
  const canStart = () => isHuman() || available.includes(mode);
  const unavailable = () => message("Doğrulanmış Test arşivi bu ortamda kullanılamıyor.",
                                    "The verified Test archive is unavailable here.");

  function updateControls() {
    start.disabled = phase !== "idle" || !canStart();
    stop.disabled = phase === "idle";
    modePicker.disabled = phase !== "idle";
  }

  function setProgress(milliseconds) {
    progress.value = milliseconds;
    count.textContent = Math.ceil((args.windowMs - milliseconds) / 1000) + message(" sn", " s");
  }

  function instruction() {
    source.textContent = isHuman() ? message("Canlı fare kaydı", "Live mouse recording")
                                   : message("Etiketli test kaydı", "Labelled test record");
    status.textContent = isHuman()
      ? message("Hedefleri fareyle seç.", "Select the targets with your mouse.")
      : canStart()
        ? message("15 saniyelik Test ayrımından rastgele kayıt.", "Random record from the 15-second Test split.")
        : unavailable();
  }

  function advance() {
    const [x, y] = TARGETS[targetIndex++ % TARGETS.length];
    target.style.left = x + "%";
    target.style.top = y + "%";
    target.textContent = String(targetIndex);
    target.setAttribute("aria-label", message("Hedef", "Target") + " " + targetIndex);
  }

  function resetCanvas() {
    points = [];
    archive = null;
    targetIndex = 0;
    setProgress(0);
    fullRedraw = true;
  }

  function begin() {
    if (phase !== "idle" || !canStart()) return;
    resetCanvas();
    if (isHuman()) {
      publish({action: "clear"});
      target.hidden = false;
      advance();
      play();
    } else {
      phase = "loading";
      pending = requestId();
      updateControls();
      status.textContent = message("Test kaydı yükleniyor…", "Loading test record…");
      draw(performance.now());
      publish({action: "start_archive", request: pending, mode});
    }
  }

  function play() {
    dimensions = [field.clientWidth, field.clientHeight];
    origin = performance.now();
    phase = "playing";
    updateControls();
    if (archive) {
      status.textContent = message("Özgün zamanlamayla oynatılıyor.", "Playing with original timing.");
    } else {
      instruction();
    }
    draw(origin);
  }

  function end(reason) {
    cancelAnimationFrame(frame);
    phase = "idle";
    updateControls();
    start.textContent = message("Yeniden başlat", "Restart test");
    target.hidden = true;
    status.textContent = reason || (archive
      ? message("Oynatma tamamlandı.", "Playback complete.")
      : message("Kayıt tamamlandı.", "Recording complete."));
    if (reason) publish({action: "clear"});
    else if (archive) publish({action: "finish_archive", request: pending});
    else publish({action: "predict", mode, points});
    pending = null;
  }

  function draw(now) {
    frame = 0;
    if (phase === "playing") {
      if (isHuman() && (field.clientWidth !== dimensions[0] || field.clientHeight !== dimensions[1])) {
        end(message("Kayıt alanı değişti. Testi yeniden başlat.", "The capture area changed. Restart the test."));
        return;
      }
      setProgress(Math.min(args.windowMs, now - origin));
    }
    const resized = size(board);
    const visible = archive ? lastAt(points, progress.value) + 1 : points.length;
    if (resized || fullRedraw) {
      grid(ctx, board.width, board.height);
      painted = 0;
      fullRedraw = false;
    }
    const project = archive ? archiveProjection(archive.bounds, board.width, board.height)
      : ([x, y]) => [x * board.width / (dimensions?.[0] || 1),
                     y * board.height / (dimensions?.[1] || 1)];
    for (let i = Math.max(1, painted); i < visible; i++) {
      const speed = archive ? archive.rates[i] : rate(points[i - 1], points[i]);
      line(ctx, project(points[i - 1]), project(points[i]), color(speed, archive?.peaks ?? 1.7));
    }
    if (archive && visible > 0 && painted === 0) {
      const [x, y] = project(points[0]);
      dot(ctx, x, y, 4, color(null, archive.peaks), "#fff");
    }
    painted = visible;
    if (phase !== "playing") return;
    if (progress.value === args.windowMs) end();
    else frame = requestAnimationFrame(draw);
  }

  field.addEventListener("pointermove", event => {
    if (phase !== "playing" || !isHuman() || event.pointerType !== "mouse") return;
    const time = Math.floor(event.timeStamp - origin);
    if (time < 0 || time >= args.windowMs || time < (points.at(-1)?.[2] ?? 0)) return;
    const bounds = field.getBoundingClientRect();
    if (points.length === 20_000) {
      end(message("Hareket sınırı aşıldı. Testi yeniden başlat.", "Movement limit exceeded. Restart the test."));
      return;
    }
    points.push([Math.round(event.clientX - bounds.left), Math.round(event.clientY - bounds.top), time]);
  }, options);
  modePicker.addEventListener("change", event => {
    mode = event.target.value;
    resetCanvas();
    start.textContent = message("Testi başlat", "Start test");
    instruction();
    updateControls();
    draw(performance.now());
    publish({action: "clear"});
  }, options);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && phase !== "idle") {
      end(message("Sekme görünür olmaktan çıktı. Testi yeniden başlat.", "The tab was hidden. Restart the test."));
    }
  }, options);
  const observer = new ResizeObserver(() => { if (phase !== "playing") draw(performance.now()); });
  observer.observe(field);
  setProgress(0);
  instruction();
  updateControls();
  return {
    update(next) {
      const oldAvailable = canStart();
      available = next.archiveModes;
      if (phase === "idle" && oldAvailable !== canStart()) instruction();
      updateControls();
      if (phase !== "loading" || next.playback?.request !== pending) return;
      if (!next.playback.points) {
        end(message("Test kaydı okunamadı veya doğrulanamadı.", "The test record could not be read or verified."));
        return;
      }
      points = next.playback.points;
      archive = prepare({points, clicks: [], windowMs: args.windowMs});
      play();
    },
    refresh() { fullRedraw = true; if (phase !== "playing") draw(performance.now()); },
    stop() { observer.disconnect(); events.abort(); cancelAnimationFrame(frame); root.remove(); },
  };
}
