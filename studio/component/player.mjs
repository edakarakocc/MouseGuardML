import {locale, t, unit} from "./i18n.mjs";
import {clockStep, color, cursorAt, formatTime, groupScale, lastAt, palette, prepare} from "./geometry.mjs";

export function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

export function button(text, action, className) {
  const control = element("button", text, className);
  control.type = "button";
  control.addEventListener("click", action);
  return control;
}

export function selector(title, choices, onChange) {
  const label = element("label", title);
  const select = element("select");
  select.setAttribute("aria-label", title);
  for (const [value, text] of Object.entries(choices)) select.add(new Option(text, value));
  select.addEventListener("change", () => onChange(select.value));
  label.append(select);
  return [label, select];
}

export function size(canvas, layer) {
  const ratio = Math.min(2, window.devicePixelRatio || 1);
  const width = Math.round(canvas.clientWidth * ratio);
  const height = Math.round(canvas.clientHeight * ratio);
  if (!width || !height || (canvas.width === width && canvas.height === height)) return false;
  canvas.width = width;
  canvas.height = height;
  if (layer) {
    layer.width = width;
    layer.height = height;
  }
  return true;
}

function css(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

export function grid(ctx, w, h) {
  ctx.fillStyle = css("--field");
  ctx.fillRect(0, 0, w, h);
  ctx.strokeStyle = css("--grid");
  ctx.lineWidth = 1;
  ctx.beginPath();
  const step = Math.max(20, Math.round(w / 24));
  for (let x = step; x < w; x += step) {
    ctx.moveTo(x, 0);
    ctx.lineTo(x, h);
  }
  for (let y = step; y < h; y += step) {
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
  }
  ctx.stroke();
}

export function dot(ctx, x, y, radius, fill, edge) {
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill();
  }
  if (edge) {
    ctx.strokeStyle = edge;
    ctx.lineWidth = 2;
    ctx.stroke();
  }
}

export function line(ctx, a, b, stroke, width = 2) {
  ctx.strokeStyle = stroke;
  ctx.lineWidth = width;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(a[0], a[1]);
  ctx.lineTo(b[0], b[1]);
  ctx.stroke();
}

export function clickMarker(ctx, x, y, buttonName) {
  const ink = {left: "#117459", right: "#ac334e", middle: "#6852b8"}[buttonName];
  dot(ctx, x, y, 7, "#f8fbff", ink);
  ctx.fillStyle = ink;
  ctx.font = "bold 9px system-ui";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText({left: "L", right: "R", middle: "M"}[buttonName], x, y);
}

function graph(parent, title, series, trace) {
  const figure = element("figure");
  figure.append(element("figcaption", title));
  const canvas = element("canvas");
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", title);
  figure.append(canvas);
  parent.append(figure);
  const background = element("canvas");
  const ctx = canvas.getContext("2d");
  let dirty = true;
  let min = Infinity;
  let max = -Infinity;
  for (const {values} of series) {
    for (const value of values) {
      if (value === null) continue;
      min = Math.min(min, value);
      max = Math.max(max, value);
    }
  }
  if (!Number.isFinite(min)) [min, max] = [0, 0];
  const horizontal = (t, w) => 37 + (w - 46) * (t / (trace.duration || 1));
  return {
    refresh() { dirty = true; },
    draw(time) {
      if (size(canvas, background)) dirty = true;
      const {width: w, height: h} = canvas;
      if (dirty) {
        const layer = background.getContext("2d");
        layer.clearRect(0, 0, w, h);
        layer.font = "10px system-ui";
        layer.fillStyle = css("--muted");
        layer.fillText(max.toLocaleString(locale(), {maximumFractionDigits: 2}), 0, 13);
        layer.fillText(min.toLocaleString(locale(), {maximumFractionDigits: 2}), 0, h - 12);
        layer.fillText("0", 37, h - 1);
        const endLabel = formatTime(trace.duration, trace);
        layer.fillText(endLabel, Math.max(47, w - layer.measureText(endLabel).width - 3), h - 1);
        line(layer, [37, h - 16], [w - 5, h - 16], css("--grid"), 1);
        for (const {values, ink} of series) {
          layer.beginPath();
          const bins = new Map();
          for (let i = 0; i < values.length; i += 1) {
            if (values[i] === null) continue;
            const x = Math.round(horizontal(trace.points[i][2], w));
            const y = h - 17 - (h - 29) * ((values[i] - min) / (max - min || 1));
            const slot = bins.get(x);
            if (slot) {
              slot[0] = Math.min(slot[0], y);
              slot[1] = Math.max(slot[1], y);
            } else bins.set(x, [y, y]);
          }
          let previous = null;
          for (const [x, [low, high]] of bins) {
            if (previous) layer.lineTo(x, low);
            else layer.moveTo(x, low);
            layer.lineTo(x, high);
            previous = x;
          }
          layer.lineWidth = 1.2;
          layer.strokeStyle = ink;
          layer.stroke();
        }
        dirty = false;
      }
      ctx.clearRect(0, 0, w, h);
      ctx.drawImage(background, 0, 0);
      const x = horizontal(Math.min(time, trace.duration), w);
      ctx.setLineDash([4, 3]);
      line(ctx, [x, 5], [x, h - 16], css("--blue"), 1.25);
      ctx.setLineDash([]);
    },
  };
}

function displaySlot(parent, trace, scale, bounds, invalidate, compact, onSelect) {
  const wrapper = element("section", null, "slot");
  if (trace.label) wrapper.dataset.label = trace.label;
  const heading = element("h2", trace.title);
  const canvas = element("canvas", null, "board");
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", `${trace.title} ${t("fare yörüngesi")}`);
  const legend = element("div", null, "legend");
  const swatch = element("span", null, "swatch");
  swatch.setAttribute("aria-hidden", "true");
  for (const ink of palette) {
    const band = element("span");
    band.style.background = ink;
    swatch.append(band);
  }
  const scaleText = element("span");
  const readout = element("span", null, "readout");
  legend.append(swatch, scaleText, readout);
  const plots = element("div", null, "plots");
  const speedPlot = graph(plots, `${t("Segment hızı")} · ${unit()}/${trace.unit}`, [{values: trace.rates, ink: "#3274f1"}], trace);
  const xyPlot = graph(plots, t("Koordinat · X mavi, Y turuncu"), [
    {values: trace.points.map(point => point[0]), ink: "#3274f1"},
    {values: trace.points.map(point => point[1]), ink: "#e47f34"},
  ], trace);
  const header = element("header", null, "slot-header");
  header.append(heading);
  if (trace.options?.length) {
    const select = element("select");
    select.setAttribute("aria-label", `${trace.title} · ${t("Kayıt")}`);
    const options = document.createDocumentFragment();
    for (const id of trace.options) options.append(new Option("#" + (id + 1), id, id === trace.selected, id === trace.selected));
    select.append(options);
    select.addEventListener("change", () => onSelect(trace.label, Number(select.value)));
    header.append(select);
  }
  wrapper.append(header, canvas, legend);
  if (!compact) wrapper.append(plots);
  parent.append(wrapper);

  const trail = element("canvas");
  const layer = trail.getContext("2d");
  const ctx = canvas.getContext("2d");
  const state = {zoom: 1, x: 0, y: 0};
  let position = -1;
  let lastMode;
  let dirty = true;
  let drag = null;
  let heatPeak = 0;
  const heat = new Map();
  const counts = trace.clickCounts || ["left", "right"].map(
    kind => trace.clicks.filter(click => click[3] === kind).length);
  const frameLegend = `${trace.points.length.toLocaleString(locale())} ${t("nokta")} · L ${counts[0]} · R ${counts[1]}`;

  function project(point) {
    const [x0, y0, x1, y1] = bounds;
    const margin = Math.min(30, canvas.width * .1);
    const fitted = Math.min((canvas.width - 2 * margin) / Math.max(x1 - x0, 1),
                            (canvas.height - 2 * margin) / Math.max(y1 - y0, 1)) * state.zoom;
    return [(point[0] - (x0 + x1) / 2) * fitted + canvas.width / 2 + state.x,
            (point[1] - (y0 + y1) / 2) * fitted + canvas.height / 2 + state.y];
  }

  canvas.addEventListener("pointerdown", event => {
    if (event.button !== 0 || state.zoom === 1) return;
    canvas.setPointerCapture(event.pointerId);
    drag = [event.clientX, event.clientY];
  });
  canvas.addEventListener("pointermove", event => {
    if (!drag) return;
    const ratio = canvas.width / canvas.clientWidth;
    state.x += (event.clientX - drag[0]) * ratio;
    state.y += (event.clientY - drag[1]) * ratio;
    drag = [event.clientX, event.clientY];
    dirty = true;
    invalidate();
  });
  canvas.addEventListener("lostpointercapture", () => { drag = null; });

  function paint(index, mode, arrows) {
    const b = project(trace.points[index]);
    if (mode === "density") {
      const cell = 14;
      const x = Math.floor(b[0] / cell) * cell;
      const y = Math.floor(b[1] / cell) * cell;
      const key = `${x}/${y}`;
      const count = (heat.get(key)?.[2] || 0) + 1;
      heat.set(key, [x, y, count]);
      heatPeak = Math.max(heatPeak, count);
      return;
    }
    if (mode === "points" || index === 0) {
      dot(layer, ...b, 2, "#3679d3");
      return;
    }
    const a = project(trace.points[index - 1]);
    const ink = mode === "speed" ? color(trace.rates[index], scale)
      : mode === "time" ? color(trace.points[index][2], trace.duration) : "#3679d3";
    line(layer, a, b, ink, 1.8);
    if (arrows && index % Math.max(1, Math.ceil(trace.points.length / 28)) === 0) {
      const distance = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (distance > 1) {
        const angle = Math.atan2(b[1] - a[1], b[0] - a[0]);
        for (const spread of [-.55, .55]) {
          const point = [b[0] - 8 * Math.cos(angle + spread), b[1] - 8 * Math.sin(angle + spread)];
          line(layer, b, point, ink);
        }
      }
    }
  }

  return {
    zoom(factor) {
      state.zoom = factor === 0 ? 1 : Math.max(1, Math.min(8, state.zoom * factor));
      if (state.zoom === 1) state.x = state.y = 0;
      dirty = true;
    },
    refresh() {
      dirty = true;
      speedPlot.refresh();
      xyPlot.refresh();
    },
    draw(seconds, mode, full, arrows) {
      const time = seconds * trace.visualScale;
      const current = lastAt(trace.points, time);
      const shown = full ? trace.points.length - 1 : current;
      const resized = size(canvas, trail);
      const paintMode = `${mode}/${arrows}`;
      if (dirty || resized || paintMode !== lastMode || shown < position) {
        grid(layer, trail.width, trail.height);
        heat.clear();
        heatPeak = 0;
        position = -1;
        lastMode = paintMode;
        dirty = false;
      }
      const densityChanged = mode === "density" && shown !== position;
      for (let i = position + 1; i <= shown; i += 1) paint(i, mode, arrows);
      position = shown;
      if (densityChanged) {
        grid(layer, trail.width, trail.height);
        for (const [x, y, count] of heat.values()) {
          layer.fillStyle = color(Math.log1p(count), Math.log1p(heatPeak));
          layer.fillRect(x, y, 13, 13);
        }
      }
      ctx.drawImage(trail, 0, 0);
      const clicksEnd = full ? trace.clicks.length - 1 : lastAt(trace.clicks, time);
      for (let i = 0; i <= clicksEnd; i += 1) {
        const click = trace.clicks[i];
        clickMarker(ctx, ...project(click), click[3]);
      }
      canvas.dataset.visibleClicks = String(clicksEnd + 1);
      const first = trace.points[0];
      if (first) dot(ctx, ...project(first), 4, "#168360", "#fff");
      if (shown >= 0 && shown === trace.points.length - 1) {
        dot(ctx, ...project(trace.points.at(-1)), 5, "#ce4559", "#fff");
      }
      const cursor = cursorAt(trace.points, time, current);
      if (cursor) {
        const [x, y] = project(cursor);
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(x + 4, y + 17);
        ctx.lineTo(x + 8, y + 11);
        ctx.lineTo(x + 15, y + 10);
        ctx.closePath();
        ctx.fillStyle = css("--ink");
        ctx.fill();
        ctx.strokeStyle = css("--surface");
        ctx.lineWidth = 1.5;
        ctx.stroke();
      }
      swatch.hidden = !["speed", "time", "density"].includes(mode);
      const text = mode === "speed" ? `0–${scale.toLocaleString(locale(), {maximumFractionDigits: 3})} ${unit()}/${trace.unit}`
        : mode === "time" ? `0–${formatTime(trace.duration, trace)}`
          : mode === "density" ? `1–${Math.max(1, heatPeak)} ${t("nokta/hücre · log renk")}` : "";
      if (scaleText.textContent !== text) scaleText.textContent = text;
      const status = `${frameLegend} · ${formatTime(Math.min(time, trace.duration), trace)}`;
      if (readout.textContent !== status) readout.textContent = status;
      if (!compact) { speedPlot.draw(time); xyPlot.draw(time); }
    },
  };
}

const controls = {
  play: '<path d="m8 5 11 7-11 7z"/>',
  pause: '<path d="M9 5v14m6-14v14"/>',
  restart: '<path d="M3 6v12m6-6 11-6v12z"/>',
  backward: '<path d="m10 7-5 5 5 5m-5-5h9a5 5 0 0 1 5 5"/>',
  forward: '<path d="m14 7 5 5-5 5m5-5h-9a5 5 0 0 0-5 5"/>',
  fullscreen: '<path d="M8 4H4v4m12-4h4v4m0 8v4h-4m-8 0H4v-4"/>',
};

function playerButton(icon, label, action, primary = false, amount = "") {
  const control = button("", action, primary ? "player-icon primary" : "player-icon");
  const mark = element("span", null, "player-glyph");
  mark.setAttribute("aria-hidden", "true");
  control.append(mark);
  if (amount) control.append(element("small", amount));
  setPlayerIcon(control, icon, label);
  return control;
}

function setPlayerIcon(control, icon, label) {
  if (control.dataset.icon !== icon) {
    control.firstChild.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + controls[icon] + '</svg>';
    control.dataset.icon = icon;
  }
  if (control.getAttribute("aria-label") !== label) {
    control.setAttribute("aria-label", label);
    control.title = label;
  }
}

export function mountPlayer(parent, traces, {startFull = false, compact = false, onSelect = () => {}} = {}) {
  const prepared = traces.map(prepare);
  const duration = Math.max(0, ...prepared.map(trace => trace.duration / trace.visualScale));
  const maximums = groupScale(prepared);
  const root = element("section", null, compact ? "shell compact" : "shell");
  if (traces.some(trace => trace.options)) root.classList.add("analysis");
  const toolbar = element("div", null, "toolbar");
  const timeline = element("div", null, "timeline");
  const area = element("div", null, "slots");
  area.style.setProperty("--count", traces.length);
  root.append(toolbar, timeline, area);
  parent.append(root);

  const state = {time: startFull ? duration : 0, mode: "speed", full: startFull, arrows: false,
                 multiplier: 1, playing: false, previous: null, animation: null};
  const comparable = prepared.every(trace => trace.source === "archive" && trace.unit === prepared[0].unit);
  const shared = comparable ? [0, 1, 2, 3].map(i => (i < 2 ? Math.min : Math.max)(...prepared.map(trace => trace.bounds[i]))) : null;
  const slots = prepared.map((trace, i) => displaySlot(area, trace, maximums[i], shared || trace.bounds, draw, compact, onSelect));
  const play = playerButton("play", t("Oynat"), toggle, true);
  const restart = playerButton("restart", t("Başa dön"), () => seek(0));
  const backward = playerButton("backward", t("Geri sar"), () => seek(state.time - 5), false, "5s");
  const forward = playerButton("forward", t("İleri sar"), () => seek(state.time + 5), false, "5s");
  const fullscreen = playerButton("fullscreen", t("Tam ekran incele"), async () => {
    if (document.fullscreenElement) await document.exitFullscreen();
    else if (root.requestFullscreen) await root.requestFullscreen().catch(() => root.classList.toggle("expanded"));
    else root.classList.toggle("expanded");
  });
  const rates = [["0.5", "0,5×"], ["1", "1×"], ["2", "2×"], ["5", "5×"], ["10", "10×"]];
  const [speedLabel, speedSelect] = selector(t("Oynatma hızı"), {}, v => { state.multiplier = Number(v); });
  for (const [value, name] of rates) speedSelect.add(new Option(name, value, value === "1", value === "1"));
  const [mode] = selector(t("Görünüm"), {
    speed: t("Hız"), plain: t("Tek renk"), time: t("Zaman"), points: t("Noktalar"), density: t("Yoğunluk"),
  }, value => {
    state.mode = value;
    draw();
  });
  const full = button(t("Tam yörünge"), () => {
    state.full = !state.full;
    draw();
  });
  const arrows = button(t("Yön"), () => {
    state.arrows = !state.arrows;
    draw();
  });
  function zoom(factor) {
    for (const slot of slots) slot.zoom(factor);
    draw();
  }
  const closer = button("+", () => zoom(1.35));
  closer.setAttribute("aria-label", t("Yakınlaştır"));
  const farther = button("−", () => zoom(1 / 1.35));
  farther.setAttribute("aria-label", t("Uzaklaştır"));
  const transport = element("div", null, "transport");
  transport.append(play, restart, backward, forward, speedLabel);
  const viewing = element("div", null, "viewing");
  viewing.append(mode, full, arrows, farther, closer, button(t("Görünümü sıfırla"), () => zoom(0)), fullscreen);
  toolbar.append(transport, viewing);
  const slider = element("input");
  slider.type = "range";
  slider.min = "0";
  slider.max = String(duration || .001);
  slider.step = "0.001";
  slider.setAttribute("aria-label", t("Zaman çizelgesi"));
  slider.addEventListener("input", () => seek(Number(slider.value)));
  const timeOutput = element("output");
  timeOutput.setAttribute("aria-live", "off");
  timeline.append(timeOutput, slider);
  const clock = prepared.find(trace => trace.duration / trace.visualScale === duration);
  const fmt = value => formatTime(value * clock.visualScale, clock);
  play.disabled = slider.disabled = restart.disabled = backward.disabled = forward.disabled = !duration;

  function draw() {
    for (const slot of slots) slot.draw(state.time, state.mode, state.full, state.arrows);
    slider.value = String(state.time);
    slider.setAttribute("aria-valuetext", fmt(state.time));
    const shown = `${fmt(state.time)} / ${fmt(duration)}`;
    if (timeOutput.textContent !== shown) timeOutput.textContent = shown;
    full.setAttribute("aria-pressed", String(state.full));
    arrows.setAttribute("aria-pressed", String(state.arrows));
    setPlayerIcon(play, state.playing ? "pause" : "play", state.playing ? t("Duraklat") : state.time > 0 && state.time < duration ? t("Devam et") : t("Oynat"));
  }

  function frame(now) {
    if (!state.playing) return;
    const delta = state.previous === null ? 0 : now - state.previous;
    state.previous = now;
    state.time = clockStep(state.time, delta, state.multiplier, duration);
    if (state.time >= duration) state.playing = false;
    draw();
    if (state.playing) state.animation = requestAnimationFrame(frame);
  }

  function pause() {
    state.playing = false;
    if (state.animation !== null) cancelAnimationFrame(state.animation);
  }

  function toggle() {
    if (state.playing) pause();
    else {
      if (state.time >= duration) {
        state.time = 0;
        state.full = false;
      }
      state.playing = true;
      state.previous = null;
      state.animation = requestAnimationFrame(frame);
    }
    draw();
  }

  function seek(time) {
    state.time = Math.max(0, Math.min(duration, time));
    state.previous = null;
    draw();
  }

  const observer = new ResizeObserver(() => draw());
  observer.observe(root);
  function refresh() {
    for (const slot of slots) slot.refresh();
    draw();
  }
  draw();
  return {refresh, stop() { pause(); observer.disconnect(); root.remove(); }};
}
