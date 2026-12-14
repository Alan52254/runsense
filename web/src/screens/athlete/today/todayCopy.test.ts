import assert from "node:assert/strict";
import test from "node:test";

import { DASHBOARD_COPY, climateShiftLabel } from "./todayCopy.ts";

const zh = DASHBOARD_COPY["zh-TW"];
const en = DASHBOARD_COPY.en;

test("the climate line reads as pace on an ordinary day", () => {
  assert.equal(climateShiftLabel(0.8, null, zh, "zh-TW"), "現在 配速慢 0.8%");
  assert.equal(climateShiftLabel(0, "evening", zh, "zh-TW"), "18:30 時段 配速不受影響");
});

test("on a high-WBGT day the climate line names the heat, not the pace", () => {
  assert.equal(climateShiftLabel(0, null, zh, "zh-TW", "VERY_HIGH"), "現在 濕熱很高");
  assert.equal(climateShiftLabel(0.2, "midday", zh, "zh-TW", "EXTREME_BLACK_FLAG"), "12:00 時段 濕熱黑旗");
  assert.equal(climateShiftLabel(0, null, en, "en", "HIGH"), "Now: high humid heat");
});
