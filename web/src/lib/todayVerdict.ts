/** Today's decision card: a one-line answer to "should I run as planned?"
 *  as a green, yellow or red light, the single reason that decided it, an
 *  explicit 「課表調整原因」 when a safety rule overrode the model, and
 *  the checks behind it for the "why" panel.
 *
 *  The light is decided by the most serious input, in this order: a red-flag
 *  body report, a black-flag WBGT, a report that needs a clinician, a rest
 *  day, any other body report, humid heat, training load, then
 *  temperature-only heat. The model never sets the light; it only orders
 *  the candidates the rules let through. */

import type { AcwrZone } from "./acwr.ts";
import type { WbgtReading, WbgtRiskTier } from "./types.ts";

type Locale = "zh-TW" | "en";

export type VerdictLight = "green" | "yellow" | "red";
export type VerdictLevel = "go" | "adjust" | "rest" | "stop";
export type TriageUrgency = "EMERGENCY" | "PROMPT_CLINICIAN" | "SELF_CARE_NEXT_STEP" | null;

export interface PreVetoPick {
  candidate_id: string | null;
  workout_type: string | null;
  duration_minutes?: number | null;
  distance_km?: number | null;
  overridden_by_rule: boolean;
  override_reason: string | null;
}

export interface VerdictInput {
  triageUrgency: TriageUrgency;
  isRestDay: boolean;
  acwrRatio: number | null;
  acwrZone: AcwrZone | null;
  wbgt: WbgtReading | null;
  /** % slower than this city's usual weather (temperature-only El Helou);
   *  used only when there is no WBGT. */
  heatPct: number;
  /** Workout types the server offered today, in rank order; empty: no plan. */
  offeredTypes: string[];
  /** Fit score (0-1) of the candidate shown, when the ranker gave one. */
  topScore: number | null;
  abstained: boolean;
  /** The model's first choice before the rules, when the server sends it. */
  preVeto: PreVetoPick | null;
}

export type FactorStatus = "ok" | "watch" | "block";

/** One check behind the verdict, in the order it was applied. */
export interface VerdictFactor {
  id: "body" | "heat" | "load" | "model";
  label: string;
  value: string;
  status: FactorStatus;
  /** Where the value comes from, so a judge can trace it. */
  source: string;
}

export interface TodayVerdict {
  light: VerdictLight;
  level: VerdictLevel;
  word: string;
  reason: string;
  /** Set when a safety rule overrode the model. */
  override: { headline: string; detail: string } | null;
  factors: VerdictFactor[];
}

/** Everything the candidate rule can offer (backend/app/training_plan_candidates.py). */
const CATALOGUE = ["REST_DAY", "RECOVERY_RUN", "EASY_RUN", "STEADY_RUN"] as const;

const TYPE_NAME: Record<string, Record<Locale, string>> = {
  REST_DAY: { "zh-TW": "休息", en: "rest" },
  REST_AND_SEEK_CARE: { "zh-TW": "休息並就醫", en: "rest and seek care" },
  RECOVERY_RUN: { "zh-TW": "恢復跑", en: "recovery run" },
  EASY_RUN: { "zh-TW": "輕鬆跑", en: "easy run" },
  STEADY_RUN: { "zh-TW": "節奏跑", en: "steady run" },
};

const typeName = (t: string | null | undefined, locale: Locale) => (t && TYPE_NAME[t]?.[locale]) ?? t ?? "";

const WORD: Record<VerdictLevel, Record<Locale, string>> = {
  go: { "zh-TW": "照課表跑", en: "Run as planned" },
  adjust: { "zh-TW": "今天降低強度", en: "Take it easier today" },
  rest: { "zh-TW": "今天休息", en: "Rest today" },
  stop: { "zh-TW": "今天不要跑", en: "Do not run today" },
};

const LIGHT: Record<VerdictLevel, VerdictLight> = { go: "green", rest: "green", adjust: "yellow", stop: "red" };

export const WBGT_TIER_NAME: Record<WbgtRiskTier, Record<Locale, string>> = {
  LOW: { "zh-TW": "低", en: "low" },
  MODERATE: { "zh-TW": "中等", en: "moderate" },
  HIGH: { "zh-TW": "高", en: "high" },
  VERY_HIGH: { "zh-TW": "很高", en: "very high" },
  EXTREME_BLACK_FLAG: { "zh-TW": "黑旗", en: "black flag" },
};

/** Temperature-only heat that changes the advice (no WBGT available). */
export const HEAT_ADJUST_PCT = 3;

export function wbgtText(w: WbgtReading, locale: Locale): string {
  const band = w.uncertaintyC !== null ? ` ±${w.uncertaintyC}` : "";
  const est = w.isEstimated ? (locale === "en" ? ", estimated" : "，估計值") : "";
  return `WBGT ${w.c.toFixed(1)}°C${band}（${WBGT_TIER_NAME[w.tier][locale]}${est}）`;
}

function overrideFor(input: VerdictInput, locale: Locale): TodayVerdict["override"] {
  const en = locale === "en";
  const headline = en ? "Workout adjustment" : "課表調整原因";
  const shown = input.offeredTypes[0];
  if (input.preVeto?.overridden_by_rule) {
    const from = typeName(input.preVeto.workout_type, locale);
    const to = typeName(shown, locale);
    const heat = input.preVeto.override_reason?.startsWith("HEAT_");
    const reason = heat ? (en ? "heat limits" : "濕熱限制") : (en ? "health checks" : "身體回報");
    const duration = input.preVeto.duration_minutes;
    const before = duration ? from + " " + duration + (en ? " min" : " 分鐘") : from;
    return {
      headline,
      detail: en ? `Comparison without ${reason} · ${before}. Current suggestion · ${to}.` : `未套用${reason}時的試算為${before}，目前建議為${to}。`,
    };
  }
  if (input.triageUrgency === null || input.offeredTypes.length === 0) return null;
  if (input.offeredTypes.includes("REST_AND_SEEK_CARE")) {
    return {
      headline,
      detail: en ? "No running workouts are available today." : "今天的選項不包含跑步訓練。",
    };
  }
  const offered = new Set(input.offeredTypes);
  const removed = CATALOGUE.filter((t) => !offered.has(t)).map((t) => typeName(t, locale));
  if (removed.length === 0) return null;
  return {
    headline,
    detail: en
      ? `Today’s options exclude ${removed.join(" and ")}.`
      : `今天的課表不包含${removed.join("和")}。`,
  };
}

function factorsFor(input: VerdictInput, locale: Locale): VerdictFactor[] {
  const en = locale === "en";
  const t = input.triageUrgency;
  const body: VerdictFactor = {
    id: "body",
    label: en ? "Body report" : "身體回報",
    value:
      t === null
        ? en ? "Nothing reported" : "沒有回報不適"
        : t === "SELF_CARE_NEXT_STEP"
          ? en ? "Discomfort reported: intensity limited" : "回報不適：限制強度"
          : t === "PROMPT_CLINICIAN"
            ? en ? "Needs a clinician first" : "需先給醫療人員評估"
            : en ? "Red-flag symptom" : "危險徵兆",
    status: t === null ? "ok" : t === "SELF_CARE_NEXT_STEP" ? "watch" : "block",
    source: en ? "Safety triage rules" : "安全分流規則",
  };
  const w = input.wbgt;
  const heat: VerdictFactor = w
    ? {
        id: "heat",
        label: en ? "Humid heat" : "濕熱",
        value: wbgtText(w, locale),
        status: w.tier === "EXTREME_BLACK_FLAG" ? "block" : w.tier === "HIGH" || w.tier === "VERY_HIGH" ? "watch" : "ok",
        source: en ? "Liljegren 2008 WBGT, World Athletics bands" : "Liljegren 2008 WBGT，世界田徑分級",
      }
    : {
        id: "heat",
        label: en ? "Heat" : "高溫",
        value: en
          ? `About ${Math.round(input.heatPct * 10) / 10}% slower than usual (temperature only)`
          : `比平常慢約 ${Math.round(input.heatPct * 10) / 10}%（只看氣溫，未計濕度）`,
        status: input.heatPct >= HEAT_ADJUST_PCT ? "watch" : "ok",
        source: en ? "El Helou 2012, temperature only" : "El Helou 2012，只用氣溫",
      };
  const z = input.acwrZone;
  const load: VerdictFactor = {
    id: "load",
    label: en ? "Training load" : "訓練負荷",
    value:
      input.acwrRatio === null
        ? en ? "Too little history" : "資料不足"
        : `${en ? "Load ratio" : "負荷比"} ${input.acwrRatio.toFixed(2)}${z === "high" || z === "alert" ? (en ? ", above usual" : "，高於平常") : ""}`,
    status: z === "high" || z === "alert" ? "watch" : "ok",
    source: en ? "Acute 7 days vs chronic 28 days" : "近 7 天 vs 28 天",
  };
  const first = input.offeredTypes[0];
  const model: VerdictFactor = {
    id: "model",
    label: en ? "Workout options" : "課表選項",
    value:
      input.offeredTypes.length === 0
        ? en ? "No ranking today" : "今天沒有排序結果"
        : input.abstained
          ? en ? "Declined to personalise: conservative default" : "資料不足以個人化：採保守預設"
          : en
            ? `${input.offeredTypes.length} options, first: ${typeName(first, locale)}`
            : `${input.offeredTypes.length} 個選項，首選${typeName(first, locale)}`,
    status: "ok",
    source: en ? "Only workouts that meet the rules are compared" : "只比較符合規則的課表",
  };
  return [body, heat, load, model];
}

export function deriveTodayVerdict(input: VerdictInput, locale: Locale): TodayVerdict {
  const en = locale === "en";
  const override = overrideFor(input, locale);
  const factors = factorsFor(input, locale);
  const make = (level: VerdictLevel, reason: string): TodayVerdict => ({
    light: LIGHT[level],
    level,
    word: WORD[level][locale],
    reason,
    override,
    factors,
  });
  const w = input.wbgt;
  const ratio = input.acwrRatio?.toFixed(2);

  if (input.triageUrgency === "EMERGENCY") {
    return make("stop", en ? "The symptoms you reported need medical care now." : "你回報的症狀需要立即就醫。");
  }
  if (w?.tier === "EXTREME_BLACK_FLAG") {
    return make(
      "stop",
      en ? `Black flag: WBGT ${w.c.toFixed(1)}°C is at or above 30°C. Do not run outdoors.` : `黑旗：WBGT ${w.c.toFixed(1)}°C 已達 30°C 以上，不要在戶外跑。`,
    );
  }
  if (input.triageUrgency === "PROMPT_CLINICIAN") {
    return make("stop", en ? "Have a clinician assess what you reported before running again." : "你回報的狀況需要先讓醫療人員評估，評估前先不跑。");
  }
  if (input.isRestDay) {
    return make("rest", en ? "A full rest day lets muscle and tendon recover." : "完整休息一天，讓肌肉和肌腱恢復。");
  }
  if (input.triageUrgency === "SELF_CARE_NEXT_STEP") {
    return make("adjust", en ? "You reported discomfort, so today stays short and low-impact." : "你回報了不適，今天以短時間、低衝擊活動為主。");
  }
  if (w?.tier === "VERY_HIGH") {
    return make(
      "adjust",
      en ? `Humid heat is very high (WBGT ${w.c.toFixed(1)}°C): run early or indoors, and go by effort, not pace.` : `濕熱很高（WBGT ${w.c.toFixed(1)}°C）：改到清晨或室內，以體感強度為準，不追配速。`,
    );
  }
  if (w?.tier === "HIGH") {
    return make(
      "adjust",
      en ? `Humid heat is high (WBGT ${w.c.toFixed(1)}°C): slow down and carry water.` : `濕熱偏高（WBGT ${w.c.toFixed(1)}°C）：放慢配速並帶水。`,
    );
  }
  if (input.acwrZone === "alert" || input.acwrZone === "high") {
    return make(
      "adjust",
      en ? `This week's load is well above your usual (load ratio ${ratio}); keep the intensity down.` : `這週負荷明顯高於平常（負荷比 ${ratio}），降低強度。`,
    );
  }
  if (!w && input.heatPct >= HEAT_ADJUST_PCT) {
    const pct = Math.round(input.heatPct * 10) / 10;
    return make("adjust", en ? `Hotter than usual for this city: slow your pace by about ${pct}%.` : `比這座城市平常熱，配速放慢約 ${pct}%。`);
  }
  if (input.abstained) {
    return make("go", en ? "Too little history to personalise yet, so the plan is the conservative default." : "資料還不夠個人化，課表採保守預設。");
  }
  return make("go", en ? "Available data suggests no change to today’s plan." : "依目前資料，今天的課表不需調整。");
}
