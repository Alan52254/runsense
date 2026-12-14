import { test } from "node:test";
import assert from "node:assert/strict";
import { demoAnswer, demoCoachTransport, demoTopic } from "./coachChatTransport.demo.ts";
import type { CoachStreamEvent } from "./apiClient.ts";

test("red-flag words win over every other topic", () => {
  assert.equal(demoTopic("胸口痛但想跑間歇"), "emergency");
  assert.equal(demoTopic("chest feels tight"), "emergency");
});

test("pain, heat and plan questions route to their own script", () => {
  assert.equal(demoTopic("左腳有點痛可以跑嗎"), "pain");
  assert.equal(demoTopic("今天 32 度要調配速嗎"), "heat");
  assert.equal(demoTopic("今天練什麼"), "plan");
});

test("every scripted reply says it is not a model's answer", async () => {
  const transport = demoCoachTransport(() => false, () => ({ loadRatio: 1.29, activityCount: 12, recentActivityCount: 4, distanceKm: 75.7 }));
  const events: CoachStreamEvent[] = [];
  let done = false;
  await transport.streamMessage([{ role: "user", content: "今天很熱" }], (e) => events.push(e), () => (done = true));
  const text = events.flatMap((e) => (e.kind === "delta" ? [e.delta] : [])).join("");
  assert.ok(done);
  assert.ok(events.some((e) => e.kind === "step"));
  assert.match(text, /離線示範回覆/);
});

test("the plan reply quotes the facts it is given, not fixed numbers", async () => {
  const transport = demoCoachTransport(() => false, () => ({ loadRatio: 1.29, activityCount: 12, recentActivityCount: 4, distanceKm: 75.7 }));
  let text = "";
  await transport.streamMessage([{ role: "user", content: "今天練什麼" }], (e) => { if (e.kind === "delta") text += e.delta; }, () => {});
  assert.match(text, /12 次、75\.7 km/);
  assert.match(text, /1\.29/);
});


test("demo reports constraints, citations, unavailable data and privacy",()=>{
  const ask=(question:string)=>demoAnswer(question,{loadRatio:1.29,activityCount:12,recentActivityCount:4,distanceKm:75.7},false);
  assert.match(ask("今天只有15分鐘幫我排課表").text,/休息/);
  assert.match(ask("只有25分鐘，膝蓋不適，課表").text,/恢復跑 20 分鐘/);
  assert.match(ask("明天會下雨嗎").text,/沒有逐時降雨/);
  assert.match(ask("幫我查看隊友的私人負荷").text,/不能查詢/);
  assert.match(ask("同時分析睡眠、FIT、天氣和課表").text,/睡眠.*FIT.*WBGT.*恢復跑/s);
  assert.match(ask("小腿脛骨漸進加載指引").text,/小腿脛骨｜漸進加載期/);
  assert.equal(ask("膝蓋疼痛有哪些恢復指引").steps.length,1);
});
