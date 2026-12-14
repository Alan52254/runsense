/** The coach Team view's 今日建議 light (ticket 08): who should drop
 *  intensity today, at a glance.
 *
 *  Built only from what each athlete shares with this team: training load
 *  needs the training_load scope and the body report needs injury_status.
 *  Heat is the same for everyone, the WBGT at the coach's own city, because
 *  location is not a shared scope. When a scope is not shared the light
 *  still shows, but says which inputs it could not see. */

import { deriveAcwrZone } from "./acwr.ts";
import type { TeamAthleteProjection, WbgtReading } from "./types.ts";
import type { VerdictLight } from "./todayVerdict.ts";

type Locale = "zh-TW" | "en";

export interface TeamTodayRisk {
  light: VerdictLight;
  /** Short advice, e.g. 降低強度. */
  advice: string;
  /** Why, in one phrase per input that raised the light. */
  reasons: string[];
  /** Inputs that were not shared, so the light could not consider them. */
  unseen: string[];
  /** Higher is more urgent; for sorting. */
  rank: number;
}

const ADVICE: Record<VerdictLight, Record<Locale, string>> = {
  green: { "zh-TW": "照課表", en: "As planned" },
  yellow: { "zh-TW": "降低強度", en: "Lower intensity" },
  red: { "zh-TW": "今天不跑", en: "No running" },
};

export function teamTodayRisk(a: TeamAthleteProjection, wbgt: WbgtReading | null, locale: Locale): TeamTodayRisk {
  const en = locale === "en";
  const reasons: string[] = [];
  const unseen: string[] = [];
  let light = "green" as VerdictLight;
  const raise = (to: VerdictLight, why: string) => {
    if (to === "red" || (to === "yellow" && light === "green")) light = to;
    reasons.push(why);
  };

  if (wbgt?.tier === "EXTREME_BLACK_FLAG") raise("red", en ? `Black flag, WBGT ${wbgt.c.toFixed(1)}°C` : `黑旗 WBGT ${wbgt.c.toFixed(1)}°C`);
  else if (wbgt?.tier === "VERY_HIGH" || wbgt?.tier === "HIGH") raise("yellow", en ? `Humid heat, WBGT ${wbgt.c.toFixed(1)}°C` : `濕熱 WBGT ${wbgt.c.toFixed(1)}°C`);

  if (a.grantedScopes.includes("injury_status")) {
    if (a.injurySeverityBand === "SEVERE") raise("red", en ? "Severe discomfort reported" : "回報嚴重不適");
    else if (a.injuryHasIssue) raise("yellow", en ? "Discomfort reported" : "回報不適");
  } else {
    unseen.push(en ? "body report" : "身體回報");
  }

  if (a.grantedScopes.includes("training_load")) {
    const zone = deriveAcwrZone(a.loadRatio);
    if (zone === "high" || zone === "alert") raise("yellow", en ? `Load ratio ${a.loadRatio!.toFixed(2)}` : `負荷比 ${a.loadRatio!.toFixed(2)}`);
  } else {
    unseen.push(en ? "training load" : "訓練負荷");
  }

  const rank = (light === "red" ? 200 : light === "yellow" ? 100 : 0) + reasons.length * 10 - unseen.length;
  return { light, advice: ADVICE[light][locale], reasons, unseen, rank };
}

/** Most urgent first; ties keep roster order. */
export function sortByTodayRisk<T>(rows: T[], risk: (row: T) => TeamTodayRisk): T[] {
  return rows
    .map((row, i) => ({ row, i, r: risk(row).rank }))
    .sort((x, y) => y.r - x.r || x.i - y.i)
    .map((x) => x.row);
}
