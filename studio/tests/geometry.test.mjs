import assert from "node:assert/strict";
import {test} from "node:test";
import {clockStep, color, cursorAt, formatTime, groupScale, lastAt, prepare, rate}
  from "../component/geometry.mjs";

const trace = {points: [[0, 0, 10], [3, 4, 20], [3, 4, 20], [11, 4, 30]],
               clicks: [[3, 4, 20, "right"]], unit: "ms", ticksPerSecond: 1000};

test("color scale, clamping, and ambiguous instantaneous rates", () => {
  assert.equal(color(0, 4), "rgb(50,116,241)");
  assert.equal(color(4, 4), "rgb(226,65,86)");
  assert.equal(color(400, 4), color(4, 4));
  assert.notEqual(color(1, 4), color(2, 4));
  assert.equal(rate(trace.points[1], trace.points[2]), null);
});

test("recording timeline and order remain immutable", () => {
  const view = prepare(trace);
  assert.equal(view.duration, 20);
  assert.deepEqual(view.rates, [null, 0.5, null, 0.8]);
  assert.deepEqual(view.clicks, [[3, 4, 10, "right"]]);
  assert.equal(lastAt(view.points, 10), 2);
  assert.deepEqual(cursorAt(view.points, 15), [7, 4]);
  assert.equal(clockStep(.01, 10, 2, 1), .03);
  assert.equal(clockStep(.01, 1000, 10, .02), .02);
  assert.equal(formatTime(120_000, trace), "2:00");
  assert.equal(trace.points[0][2], 10);
});

test("axes only share a scale for compatible units", () => {
  const a = prepare(trace);
  const b = {...a, peaks: 4};
  const c = {...b, unit: "ticks", ticksPerSecond: null};
  assert.deepEqual(groupScale([a, b]), [4, 4]);
  assert.deepEqual(groupScale([a, c]), [.8, 4]);
});

test("research windows preserve the full clock including leading silence", () => {
  const view = prepare({...trace, windowMs: 15_000});
  assert.deepEqual(view.points, trace.points);
  assert.deepEqual(view.clicks, trace.clicks);
  assert.deepEqual(view.rates, [null, 0.5, null, 0.8]);
  assert.equal(view.duration, 15_000);
  assert.equal(cursorAt(view.points, 5), null);
});

test("click-only records keep their original button and bounds", () => {
  const clickOnly = prepare({...trace, points: [], clicks: [[490, 90, 0, "right"]]});
  assert.deepEqual(clickOnly.clicks, [[490, 90, 0, "right"]]);
  assert.equal(clickOnly.duration, 0);
  assert.deepEqual(clickOnly.bounds, [490, 90, 490, 90]);
});
