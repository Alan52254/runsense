import { useState } from "react";
import { API_BASE_URL, type CoachEvidence } from "../data/apiClient.ts";
import { useAuth } from "../state/AuthContext.tsx";

const labels: Record<string, [string, string]> = {
  observe_athlete_status: ["近期訓練", "Training history"],
  get_wellness_baseline: ["睡眠與恢復", "Sleep and recovery"],
  analyze_fit_workout: ["跑步紀錄", "FIT analysis"],
  compute_heat_pace: ["天氣與配速", "Weather and pacing"],
  evaluate_training_plan: ["課表試算", "Plan evaluation"],
  retrieve_evidence: ["文獻檢索", "References"],
  generate_health_media: ["衛教素材", "Educational media"],
  privacy_guard: ["隱私檢查", "Privacy check"],
  consent_check: ["授權檢查", "Consent check"],
};

export function AnswerSources({ data, en }: { data?: CoachEvidence; en: boolean }) {
  const { auth } = useAuth();
  const [status, setStatus] = useState<"idle" | "busy" | "error">("idle");
  if (!data) return null;
  const { trace, media } = data;
  async function download() {
    if (!media || !auth?.accessToken) return;
    setStatus("busy");
    try {
      const res = await fetch(API_BASE_URL + media.download_url, {
        headers: { Authorization: "Bearer " + auth.accessToken },
        redirect: "error", cache: "no-store",
      });
      const mime = { png: "image/png", mp4: "video/mp4", svg: "image/svg+xml" }[media.media_format];
      if (!res.ok || res.headers.get("content-type")?.split(";")[0] !== mime) throw new Error();
      const url = URL.createObjectURL(await res.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "RunSense-" + media.asset_id + "." + media.media_format;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 30000);
      setStatus("idle");
    } catch {
      setStatus("error");
    }
  }
  return (
    <>
      {media && <button type="button" className="cc-chip" disabled={!auth?.accessToken || status === "busy"} onClick={download}>
        {status === "busy" ? (en ? "Downloading…" : "下載中…") : (en ? "Download guide" : "下載衛教素材")} · {media.media_format.toUpperCase()}
      </button>}
      {status === "error" && <p role="alert">{en ? "Download failed. Retry or request a new guide." : "無法下載，請重試或請教練重新產生。"}</p>}
      {trace?.length ? <details className="cc-source-checks">
        <summary>{en ? "Checks performed" : "本次查核紀錄"} · {trace.length}</summary>
        {trace.map(({ action, observation, step }) => (
          <div key={step}>
            <strong>{labels[action]?.[en ? 1 : 0] ?? action}</strong>
            <div>{observation}</div>
          </div>
        ))}
      </details> : null}
    </>
  );
}
