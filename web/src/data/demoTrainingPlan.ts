/** What GET /training-plan/today returns for the demo fixture, so the offline
 *  build shows the ranker at work instead of an empty 比較其他課表.
 *
 *  Shaped like a real response for the demo Athlete's state: moderate
 *  left-foot discomfort, which the server triages as SELF_CARE_NEXT_STEP.
 *  Under that triage the backend's candidate rule
 *  (backend/app/training_plan_candidates.py) offers only a rest day and a
 *  recovery run; the easy and steady runs never reach the model. Scores are
 *  illustrative. */

import type { PlannedSegmentWire, TrainingPlanWireResponse } from "./apiClient.ts";

const seg = (
  id: string,
  kind: string,
  label: string,
  range: [number, number],
  size: { distance_meters?: number; duration_seconds?: number },
): PlannedSegmentWire => ({
  id,
  kind,
  label,
  distance_meters: size.distance_meters ?? null,
  duration_seconds: size.duration_seconds ?? null,
  target_pace_sec_per_km: null,
  target_pace_range_sec_per_km: range,
});

export function demoTrainingPlan(localDate: string, loadRatio: number | null): TrainingPlanWireResponse {
  const ratioText = loadRatio === null ? "負荷比資料不足，維持保守有氧量" : `負荷比 ${loadRatio.toFixed(2)}，可維持少量有氧`;
  return {
    local_date: localDate,
    ranker_version: "xgb-30f-calibrated (offline demo)",
    abstained: false,
    abstention_reason: null,
    confidence: 0.41,
    reason_code: "SELF_CARE_LIMIT_INTENSITY",
    inputs: {
      acute_load: 1789,
      chronic_load: 1642.5,
      acute_chronic_ratio: loadRatio,
      observation_days: 28,
      temperature_c: 31.4,
      weather_state: "CACHED",
      triage_urgency: "SELF_CARE_NEXT_STEP",
    },
    feature_coverage: { training_load: true, weather: true, injury_triage: true },
    candidates: [
      {
        candidate_id: "demo-recovery",
        workout_type: "RECOVERY_RUN",
        duration_minutes: 20,
        distance_km: 3,
        running_allowed: true,
        provenance_rule_ids: ["BOUNDED_RECOVERY_TEMPLATE"],
        score: 0.64,
        rationale: [ratioText, "足部不適時以短時間、低衝擊為主"],
        pace_source: "rule_default",
        target_pace_s_per_km: 400,
        target_pace_range_s_per_km: [380, 420],
        segments: [
          seg("warmup", "warmup", "快走熱身", [480, 600], { duration_seconds: 300 }),
          seg("main", "work", "恢復跑", [380, 420], { duration_seconds: 900 }),
        ],
      },
      {
        candidate_id: "demo-rest",
        workout_type: "REST_DAY",
        duration_minutes: 0,
        distance_km: 0,
        running_allowed: false,
        provenance_rule_ids: ["CONSERVATIVE_REST_OPTION"],
        score: 0.36,
        rationale: ["若跑後疼痛加劇，改選完整休息"],
        pace_source: null,
        segments: [],
      },
    ],
  };
}
