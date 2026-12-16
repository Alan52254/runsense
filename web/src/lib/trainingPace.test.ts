import assert from "node:assert/strict";
import test from "node:test";
import { parseTrainingPace } from "./trainingPace.ts";

test("workout editor accepts minutes and seconds, rejects invalid pace", () => {
  assert.equal(parseTrainingPace("3:45"), 225);
  assert.equal(parseTrainingPace(" 12:00 "), 720);
  for (const invalid of ["3:60", "0:00", "d:dd", "3:4", ""]) assert.equal(parseTrainingPace(invalid), null);
});
