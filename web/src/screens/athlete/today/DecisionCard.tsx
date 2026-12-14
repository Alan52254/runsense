import { useId, useState } from "react";
import { Icon } from "../../../components/Icon.tsx";
import type { TodayVerdict } from "../../../lib/todayVerdict.ts";

type Locale = "zh-TW" | "en";

/* One mark per level, so the light never rests on colour alone. */
const LEVEL_ICON = { go: "check", rest: "moon", adjust: "gauge", stop: "alert" } as const;

export function DecisionCard({ verdict, locale }: { verdict: TodayVerdict; locale: Locale }) {
  const en = locale === "en";
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const stop = verdict.level === "stop";
  return (
    <section className="ath-decision" data-level={verdict.level} aria-label={en ? "Today's decision" : "今日判定"}>
      <div className="ath-decision-main" role={stop ? "alert" : "status"}>
        <h2><Icon name={LEVEL_ICON[verdict.level]} size={20} />{verdict.word}</h2>
        <p>{verdict.reason}</p>
      </div>
      <button type="button" className="ath-decision-why" aria-expanded={open}
        aria-controls={panelId} onClick={() => setOpen(!open)}>
        {open ? (en ? "Hide details" : "收起說明") : (en ? "Why?" : "為什麼？")}
        <Icon name="chevron-down" size={16} />
      </button>
      <div id={panelId} className="ath-decision-trace" data-open={open || undefined} inert={!open}>
        <div>
          {verdict.override && <p>{verdict.override.detail}</p>}
          <dl>
            {verdict.factors.map((f) => (
              <div key={f.id}>
                <dt>{f.label}</dt>
                <dd>{f.value}<small>{f.source}</small></dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </section>
  );
}
