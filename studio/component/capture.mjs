import {color, localFixture, rate} from "./geometry.mjs";
import {button, clickMarker, dot, element, grid, line, mountPlayer, selector, size} from "./player.mjs";

const BUTTON = {0: "left", 1: "middle", 2: "right"};
const TARGETS = [[25, 32], [72, 28], [56, 72], [28, 65]];

function download(recording) {
  const file = new Blob([JSON.stringify(recording)], {type: "application/json"});
  const url = URL.createObjectURL(file);
  const anchor = element("a");
  anchor.href = url;
  anchor.download = "mouseguard-kayit.json";
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function mountCapture(parent, publish) {
  const root = element("section", null, "shell");
  const controls = element("div", null, "capture-bar");
  const field = element("div", null, "capture-field");
  const canvas = element("canvas", null, "board");
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", "Canlı fare yörüngesi");
  const stage = element("div", null, "stage");
  const target = button("Hedef 1", onTarget);
  const checkLabel = element("label");
  const check = element("input");
  check.type = "checkbox";
  check.addEventListener("change", () => {
    if (check.checked) stop("Kutucuk işaretlendi. Kayıt tamamlandı.");
  });
  checkLabel.append(check, document.createTextNode("İnsan doğrulama kutucuğu"));
  stage.append(checkLabel, target);
  field.append(canvas, stage);

  const metrics = element("div", null, "digits");
  const pointMetric = element("span");
  const clickMetric = element("span");
  const durationMetric = element("span");
  metrics.append(pointMetric, clickMetric, durationMetric);
  const status = element("p", null, "note");
  status.setAttribute("role", "status");
  const replayArea = element("div", null, "replay");
  const startButton = button("Kaydı başlat", start, "primary");
  const stopButton = button("Durdur", () => stop("Kayıt durduruldu."));
  const resetButton = button("Temizle", () => {
    reset();
    publish({schema: 1, action: "clear"});
  });
  const replayButton = button("Tekrar oynat", replay);
  const saveButton = button("Explorer’a kaydet", () => {
    publish({...payload(), action: "save", request: Date.now()});
    status.textContent = "Kayıt analiz oturumuna gönderildi.";
  });
  const jsonButton = button("JSON indir", () => download(payload()));
  const [modeLabel, modeInput] = selector("Test", {
    quick: "Quick Test", session: "Session Test",
  }, reset);
  controls.append(modeLabel, startButton, stopButton, resetButton, replayButton, saveButton, jsonButton);
  root.append(controls, field, metrics, status);
  parent.append(root, replayArea);

  const ctx = canvas.getContext("2d");
  const trail = element("canvas");
  const layer = trail.getContext("2d");
  let points = [];
  let clicks = [];
  let counters = {left: 0, right: 0};
  let cursor = 0;
  let origin = 0;
  let captureWidth = 0;
  let captureHeight = 0;
  let elapsed = 0;
  let targetIndex = 0;
  let active = false;
  let frameId = null;
  let dirty = true;
  let player = null;

  function payload() {
    return {schema: 1, points, clicks};
  }

  function schedule() {
    if (frameId === null) frameId = requestAnimationFrame(draw);
  }

  function instructions() {
    check.checked = false;
    checkLabel.hidden = modeInput.value !== "quick";
    target.hidden = modeInput.value !== "session";
    check.disabled = target.disabled = !active;
    if (active && modeInput.value === "session") {
      const [x, y] = TARGETS[targetIndex];
      target.textContent = `Hedef ${targetIndex + 1} / ${TARGETS.length}`;
      target.style.left = `${x}%`;
      target.style.top = `${y}%`;
    }
  }

  function updateControls() {
    const empty = !(points.length || clicks.length);
    resetButton.disabled = active;
    startButton.disabled = active || !empty;
    stopButton.disabled = !active;
    modeInput.disabled = active;
    replayButton.disabled = saveButton.disabled = jsonButton.disabled = active || empty;
  }

  function reset() {
    active = false;
    points = [];
    clicks = [];
    counters = {left: 0, right: 0};
    elapsed = cursor = targetIndex = 0;
    dirty = true;
    if (player) player.stop();
    player = null;
    instructions();
    updateControls();
    status.textContent = modeInput.value === "quick"
      ? "Kaydı başlatın ve işaretçiyi alan içinde kullanarak kutucuğa ilerleyin."
      : "Kaydı başlatın ve ekrana gelen dört hedefi sırayla seçin.";
    schedule();
  }

  function start() {
    reset();
    active = true;
    origin = performance.now();
    captureWidth = field.clientWidth;
    captureHeight = field.clientHeight;
    instructions();
    updateControls();
    status.textContent = "Kayıt açık. Yalnızca işaretli alan içindeki fare olayları kaydediliyor.";
    schedule();
  }

  function stop(message) {
    if (!active) return;
    elapsed = performance.now() - origin;
    active = false;
    updateControls();
    check.disabled = target.disabled = true;
    status.textContent = message;
    schedule();
  }

  function onTarget() {
    if (!active) return;
    targetIndex += 1;
    if (targetIndex === TARGETS.length) stop("Dört hedef tamamlandı.");
    else instructions();
  }

  function normalize(event) {
    const bounds = field.getBoundingClientRect();
    return [
      (event.clientX - bounds.left) * captureWidth / bounds.width,
      (event.clientY - bounds.top) * captureHeight / bounds.height,
      Math.max(0, event.timeStamp - origin),
    ];
  }

  field.addEventListener("pointermove", event => {
    if (!active || event.pointerType !== "mouse") return;
    const point = normalize(event);
    if (points.length && point[2] < points.at(-1)[2]) return;
    points.push(point);
    if (points.length >= 20_000) stop("Hareket sınırına ulaşıldı. Kayıt durduruldu.");
    schedule();
  });
  function addClick(event) {
    if (!active || !event.isTrusted || event.detail === 0 ||
        ("pointerType" in event && event.pointerType !== "mouse")) return;
    const kind = BUTTON[event.button];
    if (!kind) return;
    const point = normalize(event);
    if (clicks.length && point[2] < clicks.at(-1)[2]) return;
    clicks.push([...point, kind]);
    if (kind in counters) counters[kind] += 1;
    if (clicks.length >= 500) stop("Tıklama sınırına ulaşıldı.");
    schedule();
  }
  field.addEventListener("click", addClick, true);
  field.addEventListener("auxclick", addClick, true);
  field.addEventListener("contextmenu", event => { if (active) event.preventDefault(); });

  function draw(now) {
    frameId = null;
    if (size(canvas, trail)) dirty = true;
    if (dirty) {
      grid(layer, trail.width, trail.height);
      cursor = 0;
      dirty = false;
    }
    const project = point => [point[0] * canvas.width / (captureWidth || 1),
                              point[1] * canvas.height / (captureHeight || 1)];
    for (let i = cursor; i < points.length; i += 1) {
      if (i === 0) dot(layer, ...project(points[i]), 3, "#2361bc");
      else line(layer, project(points[i - 1]), project(points[i]), color(rate(points[i - 1], points[i]), 3));
    }
    cursor = points.length;
    ctx.drawImage(trail, 0, 0);
    for (const click of clicks) clickMarker(ctx, ...project(click), click[3]);
    pointMetric.textContent = `${points.length.toLocaleString("tr-TR")} hareket`;
    clickMetric.textContent = `L ${counters.left} · R ${counters.right}`;
    if (active && now - origin >= 600_000) stop("On dakikalık süreye ulaşıldı.");
    durationMetric.textContent = `${((active ? now - origin : elapsed) / 1000).toFixed(1)} sn · 0–3 k/ms renk ölçeği`;
    if (active) schedule();
  }

  function replay() {
    if (player) player.stop();
    player = mountPlayer(replayArea, [{
      title: "Kayıt oynatma", source: "live", points, clicks, unit: "ms", ticksPerSecond: 1000,
    }]);
    replayArea.querySelector("button.primary")?.click();
  }

  const observer = new ResizeObserver(schedule);
  observer.observe(root);
  reset();
  return {
    refresh() { dirty = true; schedule(); player?.refresh(); },
    stop() {
      observer.disconnect();
      if (frameId !== null) cancelAnimationFrame(frameId);
      player?.stop();
      root.remove();
      replayArea.remove();
    },
  };
}

export function mountLab(parent, publish) {
  const sample = element("div");
  let player = null;
  let fixture = localFixture("route");
  const root = element("section", null, "shell");
  const controls = element("div", null, "capture-bar");
  const [label, choice] = selector("Yerel senaryo", {
    click: "Doğrudan tıklama", line: "Doğrusal hareket", route: "Sabit test yörüngesi",
  }, render);
  choice.value = "route";
  controls.append(label, button("Sentetik kaydı Explorer’a kaydet", () => {
    publish({schema: 1, ...fixture, action: "save", request: Date.now()});
  }, "primary"));
  root.append(controls, sample);
  parent.append(root);
  function render() {
    player?.stop();
    fixture = localFixture(choice.value);
    player = mountPlayer(sample, [{
      title: "Yerel sentetik kayıt", source: "lab", ...fixture, unit: "ms", ticksPerSecond: 1000,
    }], {startFull: true});
  }
  render();
  return {refresh() { player.refresh(); }, stop() { player.stop(); root.remove(); }};
}
