/** Where the coach's words are produced, said the way the server reports it.
 *
 *  The note under the composer used to say "sent to a cloud model" on every
 *  build -- false on the local-model competition machine, and false in the
 *  offline demo, where no model runs at all. */

export type CoachPrivacy =
  | { kind: "offline-demo" }
  | { kind: "checking" }
  | { kind: "local"; model: string | null }
  | { kind: "cloud"; provider: string | null }
  | { kind: "unknown" };

export function coachPrivacyFromHealth(health: {
  provider: string | null;
  model: string | null;
  privacy_mode?: "local" | "cloud";
}): CoachPrivacy {
  if (health.privacy_mode === "local") return { kind: "local", model: health.model };
  return { kind: "cloud", provider: health.provider };
}

export function coachPrivacyNote(privacy: CoachPrivacy, en: boolean): { badge: string; note: string } {
  switch (privacy.kind) {
    case "offline-demo":
      return en
        ? { badge: "Offline demo", note: "No model runs in this build: replies are pre-written and labelled as such." }
        : { badge: "離線示範", note: "此版本不連線任何模型，回覆為預先撰寫並標明的示範腳本。" };
    case "local":
      return en
        ? {
            badge: "Local model",
            note: `${privacy.model ? "Local model: " + privacy.model : "Local mode"}. Rules and tools answer training questions directly.`,
          }
        : {
            badge: "本機推論",
            note: `${privacy.model ? "本機模型為 " + privacy.model : "本機模式"}。訓練數據與限制由規則和工具直接回答。`,
          };
    case "cloud":
      return en
        ? {
            badge: "Cloud model",
            note: "Messages and the training data needed to answer are processed by a cloud model; no names, emails or accounts are sent.",
          }
        : { badge: "雲端模型", note: "對話與回答所需的訓練資料會送到雲端模型處理，不含姓名、Email 或帳號。" };
    case "checking":
      return en
        ? { badge: "Checking…", note: "Checking where the coach model runs…" }
        : { badge: "確認中", note: "正在確認教練模型的執行位置…" };
    case "unknown":
      return en
        ? { badge: "Model status unknown", note: "Could not confirm where the coach model runs; treat replies as cloud-processed." }
        : { badge: "模型位置未確認", note: "無法確認教練模型的執行位置，請視為可能經雲端處理。" };
  }
}
