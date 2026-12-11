import assert from "node:assert/strict";
import test from "node:test";
import { evaluate, GUIDANCE_NOTE, handleMessage, HELP, oneLine, parseWebhook, reportText, STOPPED, summarizeSoil, firstMean } from "../web/radar.mjs";

const r = (scenes, now = 0.2, avg = 0.2) => ({ soil: { now, avg, monthly: [] }, scenes });
const green = [{ date: "2026-12-08", ndvi: 0.7, ndmi: 0.3 }, { date: "2026-11-10", ndvi: 0.72, ndmi: 0.32 }];

test("levels", () => {
  assert.equal(evaluate(r(green)).level, "green");
  assert.equal(evaluate(r([{ date: "a", ndvi: 0.45, ndmi: -0.05 }, { date: "b", ndvi: 0.6, ndmi: 0.2 }])).level, "red");
  assert.equal(evaluate(r([{ date: "a", ndvi: 0.6, ndmi: 0.2 }, { date: "b", ndvi: 0.6, ndmi: 0.2 }], 0.1)).level, "amber");
  assert.equal(evaluate(r([{ date: "a", ndvi: 0.08, ndmi: -0.2 }])).level, "bare");
  assert.equal(evaluate(r([])).level, "unknown");
});

test("report has actions and guidance; one line has no newline", () => {
  const a = evaluate(r(green));
  assert.ok(reportText(a).includes("وش تسوي") && reportText(a).includes(GUIDANCE_NOTE));
  assert.ok(!oneLine(a).includes("\n"));
});

test("chat flow", async () => {
  const m = new Map();
  const store = { get: async (k) => m.get(k) ?? null, put: async (k, v) => m.set(k, v), del: async (k) => m.delete(k) };
  const reader = async () => r(green);
  assert.equal(await handleMessage({ from: "1", text: "هلا" }, store, reader), HELP);
  assert.match(await handleMessage({ from: "1", lat: 26.45, lon: 43.75 }, store, reader), /تم حفظ/);
  assert.match(await handleMessage({ from: "1", text: "حالة" }, store, reader), /الحقل بخير/);
  assert.equal(await handleMessage({ from: "1", text: "إيقاف" }, store, reader), STOPPED);
  assert.equal(m.size, 0);
  assert.match(await handleMessage({ from: "2", lat: 48.8, lon: 2.3 }, store, reader), /خارج المملكة/);
});

test("parsing and helpers", () => {
  const p = { entry: [{ changes: [{ value: { messages: [
    { id: "a", from: "9665", type: "location", location: { latitude: 26.4, longitude: 43.7 } },
    { id: "b", from: "9665", type: "text", text: { body: "حالة" } }] } }] }] };
  const [x, y] = parseWebhook(p);
  assert.equal(x.lat, 26.4); assert.equal(y.text, "حالة");
  const s = summarizeSoil({ time: ["2026-10-01T00:00", "2026-10-01T01:00"], soil_moisture_0_to_7cm: [0.1, 0.2] });
  assert.equal(s.monthly[0][1], 0.15);
  assert.equal(firstMean({ a: { b: { mean: 0.4 } } }), 0.4);
});
