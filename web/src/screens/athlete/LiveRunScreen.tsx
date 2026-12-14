import { tracks } from "../../lib/runTrack.ts";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Badge, Button, Card, Field, Modal, Notice, StatTile, SwitchRow } from "../../components/ui.tsx";
import { TiltCard } from "../../components/motion.tsx";
import { Icon } from "../../components/Icon.tsx";
import { RunMap3D, type RoutePoint } from "../../components/RunMap3D.tsx";
import { useLiveRun } from "../../state/LiveRunContext.tsx";
import { useWorkspace } from "../../state/WorkspaceContext.tsx";
import { useAuth } from "../../state/AuthContext.tsx";
import { useToast } from "../../state/ToastContext.tsx";
import { useLocale } from "../../state/LocaleContext.tsx";
import { formatNumber, formatPace, rpeDescription } from "../../lib/format.ts";
import { utcInstantToLocalDate } from "../../lib/dateTime.ts";
import type { FinishedRun, Lap } from "../../lib/runTimer.ts";
import type { WorkoutAssignmentSegment } from "../../lib/types.ts";
import { formatPaceSec } from "../../lib/figureFormat.ts";

function formatDuration(totalSec: number): string {
  const h = Math.floor(totalSec / 3600);
  const m = Math.floor((totalSec % 3600) / 60);
  const s = totalSec % 60;
  const mm = String(m).padStart(2, "0");
  const ss = String(s).padStart(2, "0");
  return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

const paceToMmSs = formatPaceSec;

function mmSsToPace(text: string): number | null {
  const match = /^(\d{1,2}):([0-5]?\d)$/.exec(text.trim());
  if (!match) return null;
  return Number(match[1]) * 60 + Number(match[2]);
}

/** "H:MM:SS" (e.g. "4:00:00" for a marathon goal) -- a full hours field,
 *  distinct from mmSsToPace's "M:SS" above, since a race goal time and a
 *  per-km pace need different formats and shouldn't be parsed the same. */
function parseFinishTime(text: string): number | null {
  const match = /^(\d{1,2}):([0-5]?\d):([0-5]?\d)$/.exec(text.trim());
  if (!match) return null;
  return Number(match[1]) * 3600 + Number(match[2]) * 60 + Number(match[3]);
}

const RACE_DISTANCE_PRESETS_KM = [5, 10, 21.0975, 42.195];

const HR_ARC_ZONES = [
  { zone: 1, d: "M 24 92 A 76 76 0 0 1 46 38", cls: "is-z1" },
  { zone: 2, d: "M 51 34 A 76 76 0 0 1 88 20", cls: "is-z2" },
  { zone: 3, d: "M 94 20 A 76 76 0 0 1 131 34", cls: "is-z3" },
  { zone: 4, d: "M 136 38 A 76 76 0 0 1 158 92", cls: "is-z4" },
  { zone: 5, d: "M 159 98 A 76 76 0 0 1 152 122", cls: "is-z5" },
] as const;

export interface ForerunnerDialProps {
  elapsedSec: number;
  distanceKm: number;
  paceSecPerKm: number | null;
  currentHrBpm: number | null;
  hrZone: { zone: number; label: string };
  phase: string;
  en: boolean;
  cadenceSpm?: number | null;
  caloriesKcal?: number;
  completedKm?: number;
  isManualDistance?: boolean;
  onAdjustDistance?: (deltaKm: number) => void;
  paceDeltaSec?: number;
  lapProgressKm?: string;
}

export function ForerunnerDial({
  elapsedSec,
  distanceKm,
  paceSecPerKm,
  currentHrBpm,
  hrZone,
  phase,
  en,
  cadenceSpm,
  caloriesKcal,
  completedKm,
  isManualDistance,
  onAdjustDistance,
  paceDeltaSec,
  lapProgressKm,
}: ForerunnerDialProps) {
  return (
    <TiltCard maxTilt={4} className="forerunner-dial">
      <div className="forerunner-timer-block">
        <span className="forerunner-kicker">{en ? "TIMER" : "經過時間"}</span>
        <div className="live-hero-timer">{formatDuration(elapsedSec)}</div>
      </div>

      <div className="forerunner-split">
        <div className="forerunner-cell">
          <span className="forerunner-kicker">{en ? "DISTANCE" : "距離 (KM)"}</span>
          <strong className="digits">{formatNumber(distanceKm, 2)}</strong>
          {isManualDistance && onAdjustDistance ? (
            <div className="forerunner-adjust-group" role="group" aria-label={en ? "Adjust distance" : "微調里程"}>
              <button
                type="button"
                className="forerunner-adjust-btn"
                onClick={() => onAdjustDistance(-0.1)}
                aria-label={en ? "Decrease distance by 0.1 km" : "減少 0.1 公里"}
              >
                -0.1
              </button>
              <button
                type="button"
                className="forerunner-adjust-btn"
                onClick={() => onAdjustDistance(0.1)}
                aria-label={en ? "Increase distance by 0.1 km" : "增加 0.1 公里"}
              >
                +0.1
              </button>
            </div>
          ) : (
            lapProgressKm !== undefined && (
              <span className="forerunner-subtext">
                {en ? `Lap ${lapProgressKm} km` : `本公里 ${lapProgressKm} km`}
              </span>
            )
          )}
        </div>
        <div className="forerunner-divider" aria-hidden="true" />
        <div className="forerunner-cell">
          <span className="forerunner-kicker">{en ? "PACE" : "配速 (/KM)"}</span>
          <strong className="digits">{paceSecPerKm ? formatPace(paceSecPerKm).replace("/km", "") : "—"}</strong>
          {paceDeltaSec !== undefined && paceDeltaSec !== 0 && (
            <span
              className={`forerunner-pace-delta ${paceDeltaSec < 0 ? "is-ahead" : "is-behind"}`}
              title={en ? "Pace difference vs target" : "與目標配速差距"}
            >
              {paceDeltaSec > 0 ? `+${paceDeltaSec}s` : `${paceDeltaSec}s`}
            </span>
          )}
        </div>
      </div>

      <div className="forerunner-hr-arc" aria-label={en ? "Heart rate zone gauge" : "心率區間儀表"}>
        <svg viewBox="0 0 182 128" className="forerunner-arc-svg" aria-hidden="true">
          {HR_ARC_ZONES.map((seg) => {
            const active = currentHrBpm !== null && hrZone.zone >= seg.zone;
            const current = currentHrBpm !== null && hrZone.zone === seg.zone;
            return (
              <path
                key={seg.zone}
                d={seg.d}
                className={`forerunner-arc-seg ${seg.cls}${active ? " is-active" : ""}${current ? " is-current" : ""}`}
              />
            );
          })}
        </svg>
        <div className="forerunner-hr-readout">
          <div className="forerunner-hr-val">
            <Icon name="heart" size={16} />
            <strong className="digits">{currentHrBpm ?? "—"}</strong>
            {currentHrBpm !== null && <span>bpm</span>}
          </div>
          <span className="forerunner-hr-zone">
            {phase === "idle" && currentHrBpm === null
              ? (en ? "HR Zone Ready" : "心率區間待機")
              : hrZone.label}
          </span>
        </div>
      </div>

      {/* Zone 4: Integrated 3-column telemetry sub-bar */}
      <div className="forerunner-sub-metrics" role="region" aria-label={en ? "Secondary metrics" : "次要跑步數據"}>
        <div className="forerunner-sub-cell">
          <span className="forerunner-sub-label">
            <Icon name="runner" size={13} />
            {en ? "CADENCE" : "步頻"}
          </span>
          <div className="forerunner-sub-value">
            {cadenceSpm ? (
              <>
                <strong>{cadenceSpm}</strong>{" "}
                <span className="forerunner-sub-unit">spm</span>
              </>
            ) : (
              <strong>—</strong>
            )}
          </div>
        </div>

        <div className="forerunner-sub-cell">
          <span className="forerunner-sub-label">
            <Icon name="trend" size={13} />
            {en ? "CALORIES" : "卡路里"}
          </span>
          <div className="forerunner-sub-value">
            <strong>{caloriesKcal !== undefined ? caloriesKcal : 0}</strong>{" "}
            <span className="forerunner-sub-unit">kcal</span>
          </div>
        </div>

        <div className="forerunner-sub-cell">
          <span className="forerunner-sub-label">
            <Icon name="history" size={13} />
            {en ? "COMPLETED" : "已完成"}
          </span>
          <div className="forerunner-sub-value">
            <strong>{completedKm !== undefined ? completedKm : 0}</strong>{" "}
            <span className="forerunner-sub-unit">km</span>
          </div>
        </div>
      </div>
    </TiltCard>
  );
}

/** Manual laps become one "interval" segment on the saved activity, reusing
 *  the exact distancesMeters/pacesPerRep shape that per-rep Garmin history
 *  and the coach-assigned segment cards already render (see
 *  workoutStructure.tsx's perRepBreakdown) -- so a live-monitored run's laps
 *  show up in History exactly the same way, with no new rendering path. */
function lapsToStructure(laps: Lap[], en: boolean): WorkoutAssignmentSegment[] {
  if (laps.length === 0) return [];
  return [
    {
      kind: "interval",
      label: en ? "Manual laps" : "手動記圈",
      repetitions: laps.length,
      distancesMeters: laps.map((lap) => Math.round(lap.distanceKm * 1000)),
      pacesPerRep: laps.map((lap) =>
        lap.paceSecPerKm !== null ? formatPace(lap.paceSecPerKm) : formatDuration(lap.durationSec),
      ),
    },
  ];
}

export function LiveRunScreen() {
  const { locale, t } = useLocale();
  const en = locale === "en";
  const { auth } = useAuth();
  const { logActivity, online } = useWorkspace();
  const run = useLiveRun();
  const navigate = useNavigate();
  const { push } = useToast();

  const timezone = auth?.athlete.timezone ?? "Asia/Taipei";
  const [paceText, setPaceText] = useState(paceToMmSs(run.targetPaceSecPerKm));
  const [raceDistanceText, setRaceDistanceText] = useState(
    run.raceDistanceKm !== null ? String(run.raceDistanceKm) : "",
  );
  const [raceTargetTimeText, setRaceTargetTimeText] = useState(
    run.raceTargetFinishSec !== null ? formatDuration(run.raceTargetFinishSec) : "",
  );
  const [heartRateInput, setHeartRateInput] = useState("");
  const [finished, setFinished] = useState<FinishedRun | null>(null);
  const [endConfirmationOpen, setEndConfirmationOpen] = useState(false);
  const [overallRpe, setOverallRpe] = useState(5);
  const [saving, setSaving] = useState(false);
  const [mapExpanded, setMapExpanded] = useState(false);
  const [liveGpsPoints, setLiveGpsPoints] = useState<RoutePoint[]>([]);

  useEffect(() => {
    if (!mapExpanded || run.phase !== "running" || typeof navigator === "undefined" || !("geolocation" in navigator)) {
      return;
    }
    const watchId = navigator.geolocation.watchPosition(
      (pos) => {
        const { longitude, latitude, altitude, speed } = pos.coords;
        setLiveGpsPoints((prev) => [
          ...prev,
          [longitude, latitude, altitude ?? null, speed ?? null, null],
        ]);
      },
      () => {
        // Geolocation permission denied or unavailable; RunMap3D falls back cleanly.
      },
      { enableHighAccuracy: true, maximumAge: 3000, timeout: 10000 },
    );
    return () => navigator.geolocation.clearWatch(watchId);
  }, [mapExpanded, run.phase]);

  const paceSecPerKm =
    run.mode === "auto"
      ? run.currentPaceSecPerKm
      : run.distanceKm > 0.05
        ? Math.round(run.elapsedSec / run.distanceKm)
        : null;
  const paceDeltaSec =
    run.phase === "running" && paceSecPerKm !== null ? paceSecPerKm - run.targetPaceSecPerKm : undefined;

  function logHeartRate() {
    const bpm = Number(heartRateInput);
    if (!Number.isFinite(bpm) || bpm <= 0 || bpm > 260) return;
    run.logHeartRate(bpm);
    setHeartRateInput("");
  }

  function applyPace() {
    const parsed = mmSsToPace(paceText);
    if (parsed !== null) run.setTargetPace(parsed);
    else setPaceText(paceToMmSs(run.targetPaceSecPerKm));
  }

  function applyRaceDistance() {
    const parsed = Number(raceDistanceText);
    if (Number.isFinite(parsed) && parsed > 0) run.setRaceDistanceKm(parsed);
    else setRaceDistanceText(run.raceDistanceKm !== null ? String(run.raceDistanceKm) : "");
  }

  function selectRaceDistancePreset(km: number) {
    setRaceDistanceText(String(km));
    run.setRaceDistanceKm(km);
  }

  function applyRaceTargetTime() {
    const parsed = parseFinishTime(raceTargetTimeText);
    if (parsed !== null) run.setRaceTargetFinishSec(parsed);
    else setRaceTargetTimeText(run.raceTargetFinishSec !== null ? formatDuration(run.raceTargetFinishSec) : "");
  }

  function finishRun() {
    setFinished(run.finish());
    setEndConfirmationOpen(false);
  }

  async function saveFinishedRun() {
    if (!finished) return;
    setSaving(true);
    try {
      const startedAtMs = Date.now() - finished.durationMinutes * 60_000;
      const lastHr =
        finished.hrLog.length > 0 ? finished.hrLog[finished.hrLog.length - 1].bpm : null;
      const saved = await logActivity({
        durationMinutes: Math.max(1, Math.round(finished.durationMinutes)),
        rpe: overallRpe,
        performedAtUtc: new Date(startedAtMs).toISOString(),
        localTrainingDate: utcInstantToLocalDate(startedAtMs, timezone),
        distanceKm: finished.distanceKm > 0 ? finished.distanceKm : null,
        structure: lapsToStructure(finished.laps, en),
        note:
          finished.mode === "auto"
            ? en
              ? `Live Run Monitor (target pace ${paceToMmSs(run.targetPaceSecPerKm)} /km).`
              : `即時監控記錄（配速 ${paceToMmSs(run.targetPaceSecPerKm)} /km）。`
            : lastHr !== null
              ? en
                ? `Live Run Monitor (manual mode): heart rate logged ${finished.hrLog.length} time(s), last reading ${lastHr} bpm.`
                : `即時監控記錄（手動模式）：心率共記錄 ${finished.hrLog.length} 次，最後一次 ${lastHr} bpm。`
              : en
                ? "Live Run Monitor (manual mode)."
                : "即時監控記錄（手動模式）。",
      });
      if (auth && liveGpsPoints.length > 1) tracks.set(auth.athlete.id + "/" + saved.id, liveGpsPoints);
      setLiveGpsPoints([]);
      run.reset();
      setFinished(null);
      push(
        "success",
        en ? "Training record created" : "已建立訓練紀錄",
        en
          ? "This live-monitored run has been saved to your training record."
          : "這次即時監控的結果已經寫入訓練紀錄。",
      );
      navigate("/app/history");
    } finally {
      setSaving(false);
    }
  }

  // Calculate current lap fraction
  const currentLapProgress = (run.distanceKm % 1).toFixed(2);

  if (finished) {
    return (
      <>
        <div className="page-head">
          <div>
            <h1 className="page-title">{en ? "Workout Completed!" : "本次跑步結算"}</h1>
            <p className="page-desc">
              {en
                ? "Rate your perceived exertion (RPE) to save this run to your personal log."
                : "為本次跑步評定自覺疲勞強度 (RPE)，即可存入個人跑步手帳。"}
            </p>
          </div>
        </div>
        <Card title={en ? "Workout Summary" : "跑步數據摘要"}>
          <div className="grid-3">
            <StatTile
              label={en ? "Duration" : "時長"}
              value={formatNumber(finished.durationMinutes, 1)}
              unit={en ? "min" : "分"}
            />
            <StatTile
              label={en ? "Distance" : "距離"}
              value={formatNumber(finished.distanceKm, 2)}
              unit="km"
            />
            <StatTile
              label={en ? "Average pace" : "平均配速"}
              value={finished.avgPaceSecPerKm ? formatPace(finished.avgPaceSecPerKm) : "—"}
            />
          </div>
          <div className="grid-3" style={{ marginTop: 14 }}>
            <StatTile
              label={t("calories")}
              value={finished.caloriesKcal ?? 0}
              unit="kcal"
            />
            <StatTile
              label={t("cadence")}
              value={finished.avgCadenceSpm ?? "—"}
              unit={finished.avgCadenceSpm ? "spm" : undefined}
            />
            <StatTile
              label={t("splits")}
              value={`${finished.splits?.length ?? 0} km`}
            />
          </div>
        </Card>

        {finished.laps.length > 0 && (
          <Card title={en ? "Laps" : "記圈"} subtitle={en ? "Saved with this run as its own workout structure" : "會跟這次訓練一起存成課表結構"}>
            <div className="table-scroll">
              <table className="splits-table">
                <thead>
                  <tr>
                    <th>{en ? "Lap" : "圈數"}</th>
                    <th>{en ? "Distance" : "距離"}</th>
                    <th>{t("splitsPace")}</th>
                    <th>{t("splitsDuration")}</th>
                  </tr>
                </thead>
                <tbody>
                  {finished.laps.map((lap) => (
                    <tr key={lap.lapNumber}>
                      <td><strong>{lap.lapNumber}</strong></td>
                      <td>{lap.distanceKm > 0 ? `${lap.distanceKm} km` : "—"}</td>
                      <td>{lap.paceSecPerKm !== null ? formatPace(lap.paceSecPerKm) : "—"}</td>
                      <td>{formatDuration(lap.durationSec)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}

        {finished.splits && finished.splits.length > 0 && (
          <Card title={t("splits")}>
            <div className="table-scroll">
              <table className="splits-table">
                <thead>
                  <tr>
                    <th>{en ? "KM" : "公里"}</th>
                    <th>{t("splitsPace")}</th>
                    <th>{t("splitsDuration")}</th>
                  </tr>
                </thead>
                <tbody>
                  {finished.splits.map((s) => (
                    <tr key={s.km}>
                      <td><strong>{s.km} km</strong></td>
                      <td>{formatPace(s.paceSecPerKm)}</td>
                      <td>{formatDuration(s.durationSec)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}

        <Card
          title={en ? "Perceived exertion (RPE)" : "自覺強度 RPE"}
          subtitle={en ? "Used to calculate training load (duration × RPE)" : "用來計算訓練負荷（時長 × RPE）"}
        >
          <div className="rpe-scale" role="radiogroup" aria-label={en ? "Perceived exertion (RPE)" : "自覺強度 RPE"}>
            {Array.from({ length: 10 }, (_, i) => i + 1).map((value) => (
              <button
                key={value}
                type="button"
                role="radio"
                aria-checked={overallRpe === value}
                className="rpe-step"
                data-selected={overallRpe === value}
                onClick={() => setOverallRpe(value)}
              >
                {value}
              </button>
            ))}
          </div>
          <p className="field-hint" style={{ marginTop: 8 }}>
            {overallRpe} — {rpeDescription(overallRpe)}
          </p>
        </Card>

        <div className="row" style={{ gap: 10, flexWrap: "wrap" }}>
          <Button variant="primary" size="lg" disabled={saving} onClick={() => void saveFinishedRun()}>
            {saving ? (en ? "Saving…" : "儲存中…") : (en ? "Save this run" : "儲存這次訓練")}
          </Button>
          <Button
            variant="ghost"
            onClick={() => {
              setFinished(null);
              setLiveGpsPoints([]);
              run.reset();
            }}
          >
            {en ? "Discard, don't save" : "捨棄，不儲存"}
          </Button>
        </div>
      </>
    );
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">{en ? "Run Now!" : "出發開跑！"}</h1>
          <p className="page-desc">
            {run.mode === "auto"
              ? en
                ? "Live telemetry: dynamic pace, distance, cadence, and heart rate zones."
                : "即時動態追蹤：動態配速、距離、步頻與心率區間。"
              : en
                ? "Manual mode: duration timed automatically; update distance and heart rate manually."
                : "手動模式：時長自動計時，手動調整里程與心率。"}
          </p>
        </div>
        <Badge tone={run.phase === "running" ? "good" : "neutral"} dot>
          {run.phase === "idle" && (en ? "Ready" : "準備出發")}
          {run.phase === "running" && (en ? "Running" : "跑步中")}
          {run.phase === "paused" && (en ? "Paused" : "已暫停")}
        </Badge>
      </div>

      {run.phase === "idle" && (
        <Card>
          <SwitchRow
            title={en ? "Enable race mode" : "開啟比賽模式"}
            hint={
              en
                ? "Set a race distance and goal finish time -- live-tracks your projected finish time against it."
                : "設定比賽距離與目標完賽時間，即時追蹤預估完賽時間與目標的差距。"
            }
            checked={run.raceModeEnabled}
            onChange={run.setRaceModeEnabled}
            large
          />
          {run.raceModeEnabled && (
            <>
              <hr className="divider" />
              <div className="stack-sm" style={{ marginTop: 12 }}>
                <div className="row" style={{ gap: 16, flexWrap: "wrap", alignItems: "flex-start" }}>
                  <Field label={en ? "Race distance (km)" : "比賽距離（公里）"} htmlFor="race-distance">
                    <input
                      id="race-distance"
                      className="input"
                      style={{ maxWidth: 120 }}
                      inputMode="decimal"
                      placeholder="42.195"
                      value={raceDistanceText}
                      onChange={(e) => setRaceDistanceText(e.target.value)}
                      onBlur={applyRaceDistance}
                    />
                    <div className="row" style={{ gap: 6, marginTop: 8, flexWrap: "wrap" }}>
                      {RACE_DISTANCE_PRESETS_KM.map((km) => (
                        <Button
                          key={km}
                          type="button"
                          size="sm"
                          variant="secondary"
                          onClick={() => selectRaceDistancePreset(km)}
                        >
                          {km === 21.0975 ? (en ? "Half" : "半馬") : km === 42.195 ? (en ? "Full" : "全馬") : `${km}K`}
                        </Button>
                      ))}
                    </div>
                  </Field>
                  <Field label={en ? "Goal finish time (H:MM:SS)" : "目標完賽時間（時:分:秒）"} htmlFor="race-target-time">
                    <input
                      id="race-target-time"
                      className="input"
                      style={{ maxWidth: 140 }}
                      inputMode="numeric"
                      placeholder="4:00:00"
                      value={raceTargetTimeText}
                      onChange={(e) => setRaceTargetTimeText(e.target.value)}
                      onBlur={applyRaceTargetTime}
                    />
                  </Field>
                </div>
                {run.raceDistanceKm !== null && run.raceTargetFinishSec !== null && (
                  <p className="field-hint">
                    {en
                      ? `Goal pace: ${paceToMmSs(run.raceTargetFinishSec / run.raceDistanceKm)} /km`
                      : `目標配速：${paceToMmSs(run.raceTargetFinishSec / run.raceDistanceKm)} /km`}
                  </p>
                )}
              </div>
            </>
          )}
        </Card>
      )}

      {/* Main Dynamic Monitor Display */}
      <div className="live-monitor-hero">
        <div className={`live-status-pill ${run.phase === "running" ? "running" : ""}`}>
          {run.phase === "running" && <span className="pulse-dot" />}
          <span>
            {run.phase === "idle" && (en ? "LACE UP & GO" : "穿好跑鞋，隨時出發")}
            {run.phase === "running" && (en ? "RUNNING · PACE ON TARGET" : "跑步進行時 · 配速穩定")}
            {run.phase === "paused" && (en ? "PAUSED · CATCH YOUR BREATH" : "暫停中 · 調節呼吸")}
          </span>
        </div>
        <ForerunnerDial
          elapsedSec={run.elapsedSec}
          distanceKm={run.distanceKm}
          paceSecPerKm={paceSecPerKm}
          currentHrBpm={run.currentHrBpm}
          hrZone={run.hrZone}
          cadenceSpm={run.cadenceSpm}
          caloriesKcal={run.caloriesKcal}
          completedKm={run.splits.length}
          phase={run.phase}
          en={en}
          isManualDistance={run.mode === "manual"}
          onAdjustDistance={run.addDistance}
          paceDeltaSec={paceDeltaSec}
          lapProgressKm={currentLapProgress}
        />

        <div className="live-primary-controls">
          {run.phase === "idle" && (
            <Button variant="primary" size="lg" icon="runner" onClick={run.start}>
              {en ? "Start monitoring" : "開始監控"}
            </Button>
          )}
          {run.phase === "running" && (
            <div className="live-controls-grid">
              <Button variant="secondary" size="lg" onClick={run.pause}>
                {en ? "Pause" : "暫停"}
              </Button>
              <Button variant="primary" size="lg" icon="check" onClick={run.recordLap}>
                {en ? `Lap (${run.laps.length + 1})` : `記圈（第 ${run.laps.length + 1} 圈）`}
              </Button>
              <Button variant="danger" size="lg" onClick={() => setEndConfirmationOpen(true)}>
                {en ? "End run" : "結束跑步"}
              </Button>
            </div>
          )}
          {run.phase === "paused" && (
            <div className="live-controls-grid is-paused">
              <Button variant="primary" size="lg" onClick={run.resume}>
                {en ? "Resume" : "繼續"}
              </Button>
              <Button variant="danger" size="lg" onClick={() => setEndConfirmationOpen(true)}>
                {en ? "End run" : "結束跑步"}
              </Button>
            </div>
          )}
        </div>
      </div>

      {/* Collapsible Live 3D GPS Route Map */}
      <Card
        title={en ? "3D GPS Route Map" : "跑步路線"}
        actions={
          <Button variant="ghost" size="sm" onClick={() => setMapExpanded((v) => !v)}>
            {mapExpanded ? (en ? "Hide map" : "收合地圖") : (en ? "Show 3D map" : "展開 3D 地圖")}
          </Button>
        }
      >
        {mapExpanded ? (
          <RunMap3D
            routePoints={liveGpsPoints.length >= 2 ? liveGpsPoints : null}
            distanceKm={run.distanceKm > 0 ? run.distanceKm : null}
            locale={locale}
            isLive
            height={250}
          />
        ) : (
          <p className="field-hint">
            {en
              ? "Open the 3D terrain map to track your live browser GPS route with pace & grade colors."
              : "展開後開始記錄定位，收合即暫停。軌跡只保留在目前分頁，重新整理後清除。"}
          </p>
        )}
      </Card>

      {/* Race Mode: projected finish vs. goal, live -- reads whichever
          distance/elapsed-time the auto or manual mode above is already
          producing, so it works the same regardless of which one is active. */}
      {run.raceModeEnabled && run.phase !== "idle" && (
        <Card title={en ? "Race Progress" : "比賽進度"}>
          {run.raceProjection ? (
            <div className="grid-2" style={{ gap: 16 }}>
              <StatTile
                label={en ? "Projected finish" : "預估完賽時間"}
                value={formatDuration(Math.round(run.raceProjection.projectedFinishSec))}
              />
              <StatTile
                label={en ? "vs. goal" : "與目標時間相差"}
                value={
                  <span style={{ color: run.raceProjection.deltaVsTargetSec <= 0 ? "var(--good)" : "var(--warning)" }}>
                    {run.raceProjection.deltaVsTargetSec <= 0 ? "-" : "+"}
                    {formatDuration(Math.round(Math.abs(run.raceProjection.deltaVsTargetSec)))}
                  </span>
                }
                foot={
                  <span className="field-hint">
                    {en
                      ? `Goal: ${formatDuration(run.raceTargetFinishSec ?? 0)}`
                      : `目標：${formatDuration(run.raceTargetFinishSec ?? 0)}`}
                  </span>
                }
              />
            </div>
          ) : (
            <Notice tone="neutral" icon="info">
              {en
                ? "The projection appears once you've covered some distance."
                : "累積一點距離之後，就會顯示預估完賽時間。"}
            </Notice>
          )}
        </Card>
      )}

      {/* Manual Laps -- Garmin-style: the athlete presses Lap (e.g. at the
          end of each interval rep), not an automatic per-km split. Distinct
          from "Live Splits List" below, which is automatic and per-km. */}
      {run.laps.length > 0 && (
        <Card
          title={en ? "Laps" : "記圈"}
          subtitle={
            run.phase === "running"
              ? en
                ? `Current lap: ${formatDuration(run.currentLapElapsedSec)}`
                : `本圈已經過：${formatDuration(run.currentLapElapsedSec)}`
              : undefined
          }
        >
          <div className="table-scroll">
            <table className="splits-table">
              <thead>
                <tr>
                  <th>{en ? "Lap" : "圈數"}</th>
                  <th>{en ? "Distance" : "距離"}</th>
                  <th>{t("splitsPace")}</th>
                  <th>{t("splitsDuration")}</th>
                </tr>
              </thead>
              <tbody>
                {[...run.laps].reverse().map((lap) => (
                  <tr key={lap.lapNumber}>
                    <td><strong>{lap.lapNumber}</strong></td>
                    <td>{lap.distanceKm > 0 ? `${lap.distanceKm} km` : "—"}</td>
                    <td>{lap.paceSecPerKm !== null ? formatPace(lap.paceSecPerKm) : "—"}</td>
                    <td>{formatDuration(lap.durationSec)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Live Splits List if completed >= 1km */}
      {run.splits.length > 0 && (
        <Card title={t("splits")}>
          <div className="table-scroll">
            <table className="splits-table">
              <thead>
                <tr>
                  <th>{en ? "Lap" : "分段"}</th>
                  <th>{t("splitsPace")}</th>
                  <th>{t("splitsDuration")}</th>
                </tr>
              </thead>
              <tbody>
                {run.splits.map((s) => (
                  <tr key={s.km}>
                    <td><strong>{s.km} km</strong></td>
                    <td>{formatPace(s.paceSecPerKm)}</td>
                    <td>{formatDuration(s.durationSec)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Controls & Configuration */}
      {run.mode === "auto" ? (
        <Card title={en ? "Target pace" : "目標配速"}>
          <div className="row" style={{ gap: 8 }}>
            <input
              className="input"
              style={{ maxWidth: 120 }}
              inputMode="numeric"
              placeholder="5:30"
              value={paceText}
              onChange={(e) => setPaceText(e.target.value)}
              onBlur={applyPace}
              onKeyDown={(e) => e.key === "Enter" && applyPace()}
            />
            <span className="field-hint">{en ? "min:sec / km" : "分:秒 / km"}</span>
          </div>
        </Card>
      ) : (
        <Card title={en ? "Update heart rate" : "更新心率"} subtitle={en ? "Optional — enter what you're feeling right now" : "手動輸入你當下感受到的心率，選填"}>
          <div className="row" style={{ gap: 8 }}>
            <input
              className="input"
              style={{ maxWidth: 140 }}
              type="number"
              inputMode="numeric"
              min={30}
              max={260}
              placeholder={en ? "e.g. 158" : "例如 158"}
              value={heartRateInput}
              onChange={(e) => setHeartRateInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && logHeartRate()}
            />
            <Button icon="heart" onClick={logHeartRate} disabled={!heartRateInput}>
              {en ? "Log heart rate" : "記錄心率"}
            </Button>
          </div>
        </Card>
      )}

      {!online && (
        <Notice tone="warning" icon="wifi-off">
          {en
            ? "You're offline. Once you finish, the run will still save locally and sync automatically after reconnecting."
            : "目前是離線模式。結束後儲存的訓練一樣會先寫入本機，恢復連線後自動同步。"}
        </Notice>
      )}

      <Modal
        open={endConfirmationOpen}
        title={en ? "End this run?" : "要結束這次跑步嗎？"}
        description={
          en
            ? "The timer will stop and you can review the summary before saving."
            : "計時會停止，接著可以先檢查摘要，再決定是否儲存。"
        }
        onClose={() => setEndConfirmationOpen(false)}
        footer={
          <>
            <Button onClick={() => setEndConfirmationOpen(false)}>
              {en ? "Keep running" : "繼續跑步"}
            </Button>
            <Button variant="danger" onClick={finishRun}>
              {en ? "End and review" : "結束並查看摘要"}
            </Button>
          </>
        }
      >
        <Notice tone="neutral" icon="activity">
          {en ? `Current duration: ${formatDuration(run.elapsedSec)}` : `目前時長：${formatDuration(run.elapsedSec)}`}
        </Notice>
      </Modal>
    </>
  );
}
