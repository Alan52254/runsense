import { test } from "node:test";
import assert from "node:assert/strict";
import { coachPrivacyFromHealth, coachPrivacyNote } from "./coachPrivacy.ts";

test("a local-mode server is reported as on-device, naming its model", () => {
  const privacy = coachPrivacyFromHealth({ provider: "ollama", model: "qwen2.5:7b", privacy_mode: "local" });
  assert.deepEqual(privacy, { kind: "local", model: "qwen2.5:7b" });
  const { badge, note } = coachPrivacyNote(privacy, false);
  assert.equal(badge, "本機模型・不出網");
  assert.match(note, /qwen2\.5:7b/);
  assert.doesNotMatch(note, /送到雲端/);
});

test("a server without the privacy switch is treated as cloud", () => {
  const privacy = coachPrivacyFromHealth({ provider: "groq", model: "x" });
  assert.equal(privacy.kind, "cloud");
  assert.match(coachPrivacyNote(privacy, false).note, /雲端/);
});

test("the offline demo never claims a model answered", () => {
  const { note } = coachPrivacyNote({ kind: "offline-demo" }, true);
  assert.match(note, /No model runs/);
});
