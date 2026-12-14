import { test } from "node:test";
import assert from "node:assert/strict";
import { sortByTodayRisk, teamTodayRisk } from "./teamTodayRisk.ts";
import type { TeamAthleteProjection, WbgtReading } from "./types.ts";

const athlete = (over: Partial<TeamAthleteProjection>): TeamAthleteProjection => ({
  athleteId: "a",
  name: "A",
  joinedAtUtc: "2026-01-01T00:00:00Z",
  status: "ACTIVE",
  grantedScopes: ["activity_summary", "training_load", "injury_status"],
  acuteLoadAu: 100,
  chronicLoadAu: 100,
  loadRatio: 1.0,
  dataQuality: "OK",
  lastActivityLocalDate: null,
  last14DaysLoad: [],
  injuryHasIssue: false,
  injurySeverityBand: "NONE",
  injuryFreeText: null,
  ...over,
});
const mild: WbgtReading = { c: 22, uncertaintyC: 0.7, isEstimated: true, tier: "MODERATE" };
const blackFlag: WbgtReading = { c: 31.2, uncertaintyC: 0.7, isEstimated: true, tier: "EXTREME_BLACK_FLAG" };

test("green when shared load and body are fine and the heat is mild", () => {
  assert.equal(teamTodayRisk(athlete({}), mild, "zh-TW").light, "green");
});

test("a black-flag day is red for everyone", () => {
  assert.equal(teamTodayRisk(athlete({}), blackFlag, "zh-TW").light, "red");
});

test("high load ratio turns the light yellow", () => {
  const r = teamTodayRisk(athlete({ loadRatio: 1.62 }), mild, "zh-TW");
  assert.equal(r.light, "yellow");
  assert.deepEqual(r.reasons, ["負荷比 1.62"]);
});

test("an unshared scope is never read, and is named as unseen", () => {
  // a severe report the athlete has not shared must not leak into the light
  const r = teamTodayRisk(
    athlete({ grantedScopes: ["activity_summary"], injurySeverityBand: "SEVERE", injuryHasIssue: true, loadRatio: 2 }),
    mild,
    "zh-TW",
  );
  assert.equal(r.light, "green");
  assert.deepEqual(r.unseen, ["身體回報", "訓練負荷"]);
});

test("sorting puts red before yellow before green, keeping roster order on ties", () => {
  const rows = [
    athlete({ athleteId: "g1" }),
    athlete({ athleteId: "y1", loadRatio: 1.6 }),
    athlete({ athleteId: "r1", injurySeverityBand: "SEVERE", injuryHasIssue: true }),
    athlete({ athleteId: "g2" }),
  ];
  const sorted = sortByTodayRisk(rows, (a) => teamTodayRisk(a, mild, "zh-TW")).map((a) => a.athleteId);
  assert.deepEqual(sorted, ["r1", "y1", "g1", "g2"]);
});
