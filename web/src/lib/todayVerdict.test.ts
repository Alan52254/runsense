import { test } from "node:test";
import assert from "node:assert/strict";
import { deriveTodayVerdict, type VerdictInput } from "./todayVerdict.ts";

const base: VerdictInput = {
  triageUrgency: null,
  isRestDay: false,
  acwrRatio: 1.05,
  acwrZone: "safe",
  wbgt: { c: 22.4, uncertaintyC: 0.7, isEstimated: true, tier: "MODERATE" },
  heatPct: 0.4,
  offeredTypes: ["EASY_RUN", "RECOVERY_RUN", "STEADY_RUN", "REST_DAY"],
  topScore: 0.52,
  abstained: false,
  preVeto: null,
};

test("green: nothing unusual, no override", () => {
  const v = deriveTodayVerdict(base, "zh-TW");
  assert.equal(v.light, "green");
  assert.equal(v.word, "照課表跑");
  assert.equal(v.override, null);
});

test("yellow: high WBGT adjusts and names the figure", () => {
  const v = deriveTodayVerdict({ ...base, wbgt: { c: 26.1, uncertaintyC: 0.7, isEstimated: true, tier: "HIGH" } }, "zh-TW");
  assert.equal(v.light, "yellow");
  assert.match(v.reason, /WBGT 26\.1°C/);
  assert.equal(v.factors.find((f) => f.id === "heat")?.status, "watch");
});

test("red: black-flag WBGT stops the day even with no body report", () => {
  const v = deriveTodayVerdict({ ...base, wbgt: { c: 33.3, uncertaintyC: 0.7, isEstimated: true, tier: "EXTREME_BLACK_FLAG" } }, "zh-TW");
  assert.equal(v.light, "red");
  assert.equal(v.level, "stop");
  assert.match(v.reason, /黑旗/);
});

test("red: a red-flag report outranks everything", () => {
  const v = deriveTodayVerdict({ ...base, triageUrgency: "EMERGENCY", offeredTypes: ["REST_AND_SEEK_CARE"] }, "zh-TW");
  assert.equal(v.light, "red");
  assert.equal(v.override?.headline, "課表調整原因");
  assert.match(v.override?.detail ?? "", /不包含跑步訓練/);
});

test("override: the rules' removals are named when the server sends no pre-veto pick", () => {
  const v = deriveTodayVerdict({ ...base, triageUrgency: "SELF_CARE_NEXT_STEP", offeredTypes: ["RECOVERY_RUN", "REST_DAY"] }, "zh-TW");
  assert.equal(v.light, "yellow");
  assert.equal(v.override?.headline, "課表調整原因");
  assert.equal(v.word, "今天降低強度");
  assert.equal(v.override?.detail, "今天的課表不包含輕鬆跑和節奏跑。");
});

test("override: a pre-veto pick from the server is quoted as the model's first choice", () => {
  const v = deriveTodayVerdict(
    {
      ...base,
      offeredTypes: ["RECOVERY_RUN", "REST_DAY"],
      preVeto: { candidate_id: "c1", workout_type: "STEADY_RUN", overridden_by_rule: true, override_reason: null },
    },
    "zh-TW",
  );
  assert.equal(v.override?.detail, "模型首選是節奏跑，安全規則改為恢復跑。");
});

test("no WBGT: falls back to temperature-only heat and says humidity is missing", () => {
  const v = deriveTodayVerdict({ ...base, wbgt: null, heatPct: 4.26 }, "zh-TW");
  assert.equal(v.light, "yellow");
  assert.match(v.factors.find((f) => f.id === "heat")?.value ?? "", /未計濕度/);
});

test("why panel lists the four checks in the order they were applied", () => {
  assert.deepEqual(deriveTodayVerdict(base, "en").factors.map((f) => f.id), ["body", "heat", "load", "model"]);
});
