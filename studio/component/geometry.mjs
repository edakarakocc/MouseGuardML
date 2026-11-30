import {locale, secondsUnit} from "./i18n.mjs";

// Display computations only. These values do not enter the academic ML pipeline.
export const palette = ["#3274f1", "#15bfe0", "#23ae71", "#e4c227", "#f0832f", "#e24156"];

export function rate(a, b) {
  const dt = b[2] - a[2];
  return dt > 0 ? Math.hypot(b[0] - a[0], b[1] - a[1]) / dt : null;
}

export function color(value, max) {
  if (value === null || !Number.isFinite(value)) return "#8294ac";
  const scaled = Math.max(0, Math.min(1, value / (max || 1))) * (palette.length - 1);
  const lower = palette[Math.floor(scaled)];
  const upper = palette[Math.ceil(scaled)];
  const fraction = scaled % 1;
  const channel = (hex, i) => parseInt(hex.slice(i, i + 2), 16);
  const rgb = [1, 3, 5].map(i =>
    Math.round(channel(lower, i) * (1 - fraction) + channel(upper, i) * fraction));
  return `rgb(${rgb.join(",")})`;
}

export function lastAt(events, time) {
  let first = 0;
  let end = events.length;
  while (first < end) {
    const middle = (first + end) >>> 1;
    if (events[middle][2] <= time) first = middle + 1;
    else end = middle;
  }
  return first - 1;
}

export function cursorAt(points, time, index = lastAt(points, time)) {
  if (index < 0) return null;
  const point = points[index];
  const next = points[index + 1];
  if (!next) return point;
  const fraction = Math.min(1, (time - point[2]) / (next[2] - point[2]));
  return [point[0] + (next[0] - point[0]) * fraction,
          point[1] + (next[1] - point[1]) * fraction];
}

export function prepare(trace) {
  const {points, clicks} = trace;
  const origin = Number.isFinite(trace.windowMs) ? 0
    : Math.min(points[0]?.[2] ?? Infinity, clicks[0]?.[2] ?? Infinity);
  const shift = events => events.map(([x, y, t, ...rest]) => [x, y, t - origin, ...rest]);
  const shifted = shift(points);
  const shiftedClicks = shift(clicks);
  const rates = shifted.map((point, i) => i ? rate(shifted[i - 1], point) : null);
  let peaks = 0;
  for (const speed of rates) if (speed !== null && speed > peaks) peaks = speed;
  const bounds = [Infinity, Infinity, -Infinity, -Infinity];
  for (const events of [shifted, shiftedClicks]) {
    for (const [x, y] of events) {
      bounds[0] = Math.min(bounds[0], x);
      bounds[1] = Math.min(bounds[1], y);
      bounds[2] = Math.max(bounds[2], x);
      bounds[3] = Math.max(bounds[3], y);
    }
  }
  const duration = Math.max(trace.windowMs ?? 0, shifted.at(-1)?.[2] ?? 0, shiftedClicks.at(-1)?.[2] ?? 0);
  return {
    ...trace, points: shifted, clicks: shiftedClicks, rates, duration, peaks,
    bounds: Number.isFinite(bounds[0]) ? bounds : [0, 0, 1, 1],
    visualScale: trace.ticksPerSecond || 1000,
  };
}

export function formatTime(ticks, trace) {
  if (!trace.ticksPerSecond) return `${Math.round(ticks).toLocaleString(locale())} ${trace.unit}`;
  const seconds = ticks / trace.ticksPerSecond;
  if (seconds < 60) return `${seconds.toLocaleString(locale(), {maximumFractionDigits: 2})} ${secondsUnit()}`;
  return `${Math.floor(seconds / 60)}:${Math.floor(seconds % 60).toString().padStart(2, "0")}`;
}

export function groupScale(traces) {
  const comparable = traces.every(trace =>
    trace.unit === traces[0].unit && trace.ticksPerSecond === traces[0].ticksPerSecond);
  const common = comparable ? Math.max(0, ...traces.map(trace => trace.peaks)) : null;
  return traces.map(trace => common ?? trace.peaks);
}

export function clockStep(seconds, elapsedMilliseconds, multiplier, duration) {
  return Math.min(duration, seconds + Math.max(0, elapsedMilliseconds) * multiplier / 1000);
}

export function localFixture(kind) {
  const line = Array.from({length: 61}, (_, i) => [70 + 7 * i, 210 - 2 * i, 20 * i]);
  const route = [[70, 190, 0], [120, 126, 170], [192, 100, 370], [280, 145, 690],
                 [355, 220, 915], [420, 210, 1250], [490, 90, 1760]];
  const point = [490, 90, 0];
  if (kind === "click") return {points: [], clicks: [[...point, "left"]]};
  if (kind === "line") return {points: line, clicks: [[...line.at(-1), "left"]]};
  return {points: route, clicks: [[...route[3], "right"], [...route.at(-1), "left"]]};
}
