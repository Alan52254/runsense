import { useEffect, useRef, useState } from "react";
import { Card, Badge, Button, Notice } from "./ui.tsx";
import { evaluateTrainingPlan } from "../data/apiClient.ts";
import type { TrainingPlanWireResponse } from "../data/apiClient.ts";
import { useWorkspace } from "../state/WorkspaceContext.tsx";
import { useAuth } from "../state/AuthContext.tsx";
import { useLocale } from "../state/LocaleContext.tsx";
import { conditionsCostLabel, personalisationLabel, planTypeLabel } from "../lib/planLabels.ts";

/** Explore a different day's conditions.
 *
 *  The Athlete states conditions; RunSense works the day out against them
 *  using exactly the same evaluation that produces today's plan. What comes
 *  back is never presented as an instruction -- it is clearly a different
 *  day, and one action returns to the real one.
 */

const TEMPERATURE_MIN = 5;
const TEMPERATURE_MAX = 40;
const HUMIDITY_MIN = 30;
const HUMIDITY_MAX = 95;

export function ConditionsExplorer({
  actualTemperatureC,
  actualHumidityPct,
}: {
  actualTemperatureC: number | null;
  actualHumidityPct: number | null;
}) {
  const { auth } = useAuth();
  const { locale } = useLocale();
  const en = locale === "en";

  const startingTemperature = clamp(
    actualTemperatureC ?? 24,
    TEMPERATURE_MIN,
    TEMPERATURE_MAX,
  );
  const startingHumidity = clamp(actualHumidityPct ?? 70, HUMIDITY_MIN, HUMIDITY_MAX);

  const { myAssignedWorkouts, liveTrainingPlan } = useWorkspace();
  const [minutes, setMinutes] = useState<number | undefined>();
  const [temperature, setTemperature] = useState(startingTemperature);
  const [humidity, setHumidity] = useState(startingHumidity);
  const [exploring, setExploring] = useState(false);
  const [result, setResult] = useState<TrainingPlanWireResponse | null>(null);
  const [status, setStatus] = useState<"idle" | "working" | "error">("idle");

  // Only the most recent request may land: dragging a slider fires many.
  const requestSeq = useRef(0);

  useEffect(() => {
    if (!exploring || !auth?.accessToken) return;

    const seq = ++requestSeq.current;
    const token = auth.accessToken;
    setResult(null);
    setStatus("working");

    const timer = window.setTimeout(() => {
      evaluateTrainingPlan(token, {
        available_minutes: minutes,
        temperature_c: temperature,
        humidity_pct: humidity,
        label: en ? "Stated conditions" : "指定條件",
      })
        .then((response) => {
          if (seq !== requestSeq.current) return;
          setResult(response);
          setStatus("idle");
        })
        .catch(() => {
          if (seq !== requestSeq.current) return;
          setStatus("error");
        });
    }, 250);

    return () => { requestSeq.current++; window.clearTimeout(timer); };
  }, [exploring, minutes, temperature, humidity, auth?.accessToken, en]);

  function backToToday() {
    requestSeq.current += 1;
    setExploring(false);
    setResult(null);
    setStatus("idle");
    setMinutes(undefined);
    setTemperature(startingTemperature);
    setHumidity(startingHumidity);
  }

  if (!auth?.accessToken) return <p className="field-hint">{en ? "Connect to the server to compare training options." : "離線示範僅顯示範例天氣。連上伺服器後可試算訓練選項。"}</p>;
  const scenario = result?.scenario;
  const assigned = myAssignedWorkouts.filter(w => w.localDate === result?.local_date && w.status === "SCHEDULED");
  const baseline = liveTrainingPlan?.local_date === result?.local_date ? liveTrainingPlan?.candidates[0] : undefined;
  const first = result?.candidates[0];
  const costText = conditionsCostLabel(scenario?.speed_loss_pct ?? null, locale);
  const personalisation = result
    ? personalisationLabel(result.confidence, result.abstained, locale)
    : null;

  return (
    <Card
      title={en ? "Compare training options" : "試算今天的訓練"}
      subtitle={
        en
          ? "Change time and weather without editing your plan."
          : "調整時間與天氣，比較可行選項。試算不會更動課表。"
      }
      actions={
        exploring ? (
          <Button size="sm" variant="secondary" onClick={backToToday}>
            {en ? "Back to today" : "回到今天"}
          </Button>
        ) : undefined
      }
    >
      <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <label>
          {en ? "Time available" : "可用時間"}
          <select className="input" value={minutes ?? ""} onChange={event => {
            setMinutes(event.target.value ? Number(event.target.value) : undefined);
            setExploring(true);
          }}>
            <option value="">{en ? "Use today’s settings" : "沿用今日設定"}</option>
            {[15, 20, 25, 30, 40, 45, 60].map(n => <option value={n} key={n}>{n} {en ? "min" : "分鐘"}</option>)}
          </select>
        </label>
        <SliderRow
          label={en ? "Temperature" : "氣溫"}
          value={temperature}
          min={TEMPERATURE_MIN}
          max={TEMPERATURE_MAX}
          step={1}
          suffix="°C"
          onChange={(next) => {
            setTemperature(next);
            setExploring(true);
          }}
        />
        <SliderRow
          label={en ? "Humidity" : "濕度"}
          value={humidity}
          min={HUMIDITY_MIN}
          max={HUMIDITY_MAX}
          step={5}
          suffix="%"
          onChange={(next) => {
            setHumidity(next);
            setExploring(true);
          }}
        />

        {!exploring && (
          <div style={{ fontSize: 13, color: "var(--text-muted)" }}>
            {en
              ? "Move a slider to explore. Nothing here changes your actual plan."
              : "拖動上面的滑桿開始試算。這裡的內容不會更動你今天真正的課表。"}
          </div>
        )}

        {exploring && (
          <>
            {status === "working" && <p role="status">{en ? "Comparing…" : "重新試算中…"}</p>}
            {result && <div aria-live="polite" className="rs-comparison">
              {assigned.length > 0 ? <p>{en ? "Coach plan" : "教練原訂"} · {assigned.map(w => w.title).join("、")}</p>
                : baseline && <p>{en ? "Today’s suggestion" : "今日建議"} · {planTypeLabel(baseline.workout_type, locale)} {baseline.duration_minutes || ""}{baseline.duration_minutes ? (en ? " min" : " 分鐘") : ""}</p>}
              {first && <strong>{en ? "Simulation" : "試算結果"} · {planTypeLabel(first.workout_type, locale)} {first.duration_minutes || ""}{first.duration_minutes ? (en ? " min" : " 分鐘") : ""}</strong>}
              {scenario?.wbgt_c != null && <p>WBGT {scenario.wbgt_c.toFixed(1)} °C {scenario.wbgt_risk_tier === "EXTREME_BLACK_FLAG" && (en ? " · No outdoor running" : " · 排除戶外跑步")}</p>}
              {Boolean(scenario?.excluded_by_time_budget?.length) && <p>{en ? "Excluded for exceeding the time limit" : "超出時間而排除的選項"} · {scenario?.excluded_by_time_budget.length}</p>}
            </div>}
            <Notice tone="accent" icon="info" title={en ? "Different conditions" : "這是假設的條件"}>
              {en
                ? `Worked out for ${Math.round(temperature)}°C and ${Math.round(humidity)}% humidity — not for today's actual conditions.`
                : `以 ${Math.round(temperature)}°C、濕度 ${Math.round(humidity)}% 推算，不是今天的實際天候。`}
            </Notice>

            {status === "error" && (
              <Notice tone="warning" icon="alert">
                {en
                  ? "Could not work that out just now. Your actual plan is unaffected."
                  : "目前無法完成試算，你今天的課表不受影響。"}
              </Notice>
            )}

            {scenario?.pacing_is_extrapolated && (
              <Notice tone="warning" icon="alert">
                {en
                  ? "These conditions are beyond what the underlying research measured, so treat the pace figure as a rough estimate."
                  : "這個條件超出了原始研究實測的範圍，配速數字請當作粗略估計。"}
              </Notice>
            )}

            {first?.running_allowed && costText && (
              <div
                style={{
                  padding: "12px 14px",
                  borderRadius: 12,
                  backgroundColor: "var(--surface-sunken)",
                  border: "1px solid var(--border)",
                }}
              >
                <div style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 4 }}>
                  {en ? "Expected pace" : "預期配速"}
                </div>
                <div style={{ fontSize: 15, fontWeight: 700 }}>{costText}</div>
              </div>
            )}

            {result && (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 8,
                    flexWrap: "wrap",
                  }}
                >
                  <div style={{ fontSize: 13, fontWeight: 700 }}>
                    {en ? "Options for that day" : "那一天的可選課表"}
                  </div>
                  {personalisation && (
                    <Badge tone={personalisation.isConservative ? "warning" : "good"}>
                      {personalisation.text}
                    </Badge>
                  )}
                </div>

                {result.candidates.map((candidate, index) => (
                  <div
                    key={candidate.candidate_id}
                    style={{
                      display: "flex",
                      alignItems: "baseline",
                      justifyContent: "space-between",
                      gap: 10,
                      padding: "10px 12px",
                      borderRadius: 10,
                      border:
                        index === 0 ? "1px solid var(--accent-ring)" : "1px solid var(--border)",
                      backgroundColor:
                        index === 0 ? "var(--accent-soft)" : "var(--surface-sunken)",
                    }}
                  >
                    <div style={{ fontWeight: index === 0 ? 750 : 600, fontSize: 13.5 }}>
                      {planTypeLabel(candidate.workout_type, locale)}
                    </div>
                    <div style={{ fontSize: 12.5, color: "var(--text-muted)" }}>
                      {candidate.duration_minutes > 0
                        ? `${candidate.duration_minutes} ${en ? "min" : "分鐘"}`
                        : en
                          ? "No run"
                          : "不跑"}
                      {candidate.distance_km > 0 ? ` · ${candidate.distance_km} km` : ""}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </Card>
  );
}

function SliderRow({
  label,
  value,
  min,
  max,
  step,
  suffix,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  suffix: string;
  onChange: (next: number) => void;
}) {
  return (
    <label style={{ display: "block" }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "baseline",
          marginBottom: 6,
        }}
      >
        <span style={{ fontSize: 13, fontWeight: 600 }}>{label}</span>
        <span className="tnum" style={{ fontSize: 15, fontWeight: 750, color: "var(--accent)" }}>
          {Math.round(value)}
          {suffix}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
        style={{ width: "100%", accentColor: "var(--accent)" }}
      />
    </label>
  );
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}
