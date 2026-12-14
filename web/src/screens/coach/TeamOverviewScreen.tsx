import { acwrValueText } from "../../lib/acwr.ts";
import { useNavigate } from "react-router-dom";
import { Badge, Card, Notice } from "../../components/ui.tsx";
import { GlassPanel } from "../../components/motion.tsx";
import "../../styles/coach.css";
import { Avatar } from "../../components/ui.tsx";
import { Sparkline } from "../../components/charts.tsx";
import {
  DataQualityBadge,
  MaskedValue,
  SeverityBadge,
} from "../../components/domain.tsx";
import { useWorkspace } from "../../state/WorkspaceContext.tsx";
import { apiConfigured } from "../../data/apiClient.ts";
import { formatNumber, formatRelative } from "../../lib/format.ts";
import { DEMO_TEAM_NAME } from "../../data/demoData.ts";
import { useLocale } from "../../state/LocaleContext.tsx";
import { Row, Stack } from "../../components/Layout.tsx";
import { Text } from "../../components/Text.tsx";
import { useMemo, useState } from "react";
import { Icon } from "../../components/Icon.tsx";
import { sortByTodayRisk, teamTodayRisk, type TeamTodayRisk } from "../../lib/teamTodayRisk.ts";
import { wbgtText } from "../../lib/todayVerdict.ts";
import type { WbgtReading } from "../../lib/types.ts";

const LIGHT_ICON = { green: "check", yellow: "gauge", red: "alert" } as const;

/** 今日建議 cell: the light, the advice in words, then why and what it could not see. */
function TodayRiskCell({ risk, en }: { risk: TeamTodayRisk; en: boolean }) {
  return (
    <div className={`co-today is-${risk.light}`}>
      <span className="co-today-advice">
        <Icon name={LIGHT_ICON[risk.light]} size={15} />
        {risk.advice}
      </span>
      {risk.reasons.length > 0 && <span className="co-today-why">{risk.reasons.join(en ? "; " : "；")}</span>}
      {risk.unseen.length > 0 && (
        <span className="co-today-unseen">
          {en ? `Not shared: ${risk.unseen.join(", ")}` : `未授權：${risk.unseen.join("、")}`}
        </span>
      )}
    </div>
  );
}

export function TeamOverviewScreen() {
  const { locale, t } = useLocale();
  const en = locale === "en";
  const navigate = useNavigate();
  const { coachRoster, departedNotice, consentRevokedAt, liveTeamName, rosterStatus, liveWeather, weather } =
    useWorkspace();
  const teamName = apiConfigured
    ? (liveTeamName ?? (en ? "No team assigned" : "尚未指派團隊"))
    : (en ? t("teamName") : DEMO_TEAM_NAME);
  const consentLabel = {
    activity_summary: en ? "Training summary" : "訓練摘要",
    training_load: en ? "Training-load trend" : "訓練負荷趨勢",
    injury_status: en ? "Body-status summary" : "身體回報（有無不適／程度）",
  } as const;

  // Ticket 08: one light per athlete for today. Heat is the WBGT at the
  // coach's own city (location is not a shared scope); the rest comes only
  // from the scopes each athlete shares.
  const teamWbgt: WbgtReading | null = apiConfigured
    ? liveWeather?.wbgt_c != null && liveWeather.wbgt_risk_tier
      ? {
          c: liveWeather.wbgt_c,
          uncertaintyC: liveWeather.wbgt_uncertainty_c ?? null,
          isEstimated: liveWeather.wbgt_is_estimated ?? true,
          tier: liveWeather.wbgt_risk_tier,
        }
      : null
    : (weather.wbgt ?? null);
  const [sortByRisk, setSortByRisk] = useState(true);
  const risks = useMemo(
    () => new Map(coachRoster.map((a) => [a.athleteId, teamTodayRisk(a, teamWbgt, locale)])),
    [coachRoster, teamWbgt, locale],
  );
  const rows = sortByRisk ? sortByTodayRisk(coachRoster, (a) => risks.get(a.athleteId)!) : coachRoster;
  const needAction = [...risks.values()].filter((r) => r.light !== "green").length;

  const withLoad = coachRoster.filter((a) => a.grantedScopes.includes("training_load"));
  const withInjury = coachRoster.filter((a) => a.grantedScopes.includes("injury_status"));
  const flagged = coachRoster.filter((a) => a.injuryHasIssue === true);

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="page-title">{teamName}</h1>
          <p className="page-desc">
            {en ? "The roster follows each athlete's current sharing settings. Data they do not share is not displayed." : "名單會依每位選手目前的分享設定更新；未分享的內容不會顯示。"}
          </p>
        </div>
      </div>

      {apiConfigured && rosterStatus === "error" && (
        <Notice tone="critical" icon="alert" title={en ? "Unable to load team roster" : "無法載入團隊名單"}>
          {en ? "Check your connection and try again." : "請確認網路連線後重試。"}
        </Notice>
      )}

      {apiConfigured && rosterStatus === "loading" && coachRoster.length === 0 && (
        <Notice tone="neutral" icon="info">
          {en ? "Loading the team roster from the server…" : "正在向伺服器取得團隊名單…"}
        </Notice>
      )}

      {consentRevokedAt && (
        <Notice tone="warning" icon="refresh">
          {en ? "An athlete updated their sharing settings. The roster is refreshing." : "選手已更新分享設定，名單內容正在重新整理。"}
        </Notice>
      )}

      <GlassPanel as="section" padding="none" className="co-panel">
        <header className="co-panel-head">
          <h2 className="co-panel-title">{en ? "Athlete status" : "選手狀態"}</h2>
          <p className="co-panel-sub">{en ? "Fields without consent say “Not authorized” instead of appearing blank, which could be misread as no data." : "未授權的欄位顯示為「未授權」，而不是空白 —— 空白會被誤讀成「沒有資料」。"}</p>
          <div className="co-today-bar">
            <p className="co-today-summary" role="status">
              <strong>
                {en ? `${needAction} of ${coachRoster.length} should change today's plan` : `今天有 ${needAction} / ${coachRoster.length} 位需要調整`}
              </strong>
              <span>
                {teamWbgt
                  ? `${en ? "Heat at your city: " : "你所在城市的濕熱："}${wbgtText(teamWbgt, locale)}`
                  : en ? "No WBGT for your city yet; heat is not part of these lights." : "你所在城市還沒有 WBGT，這些燈號未計入濕熱。"}
              </span>
            </p>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              aria-pressed={sortByRisk}
              onClick={() => setSortByRisk((v) => !v)}
            >
              <Icon name="trend" size={15} />
              {sortByRisk ? (en ? "Sorted by today's risk" : "依今日風險排序") : (en ? "Roster order" : "依名單順序")}
            </button>
          </div>
        </header>
        <div className="table-scroll">
          <table className="table co-table">
            <thead>
              <tr>
                <th>{en ? "Athlete" : "選手"}</th>
                <th>{en ? "Today" : "今日建議"}</th>
                <th>{en ? "Last workout" : "最近訓練"}</th>
                <th className="num">{en ? "7-day load" : "7 天負荷"}</th>
                <th className="num">{en ? "28-day weekly equivalent" : "28 天週等效"}</th>
                <th className="num">ACWR</th>
                <th>{en ? "Last 14 days" : "近 14 天"}</th>
                <th>{en ? "Data quality" : "資料品質"}</th>
                <th>{en ? "Body report" : "身體回報"}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((athlete) => {
                const loadGranted = athlete.grantedScopes.includes("training_load");
                const injuryGranted = athlete.grantedScopes.includes("injury_status");
                const summaryGranted = athlete.grantedScopes.includes("activity_summary");

                return (
                  <tr
                    key={athlete.athleteId}
                    className="is-clickable"
                    onClick={() => navigate(`/coach/athletes/${athlete.athleteId}`)}
                  >
                    <td>
                      <Row gap={3}>
                        <Avatar name={athlete.name} />
                        <Stack gap={1}>
                          <Text variant="label" as="div">{athlete.name}</Text>
                          <Text variant="caption" as="div">
                            {en ? `${athlete.grantedScopes.length} / 4 scopes shared` : `${athlete.grantedScopes.length} / 4 項授權`}
                          </Text>
                        </Stack>
                      </Row>
                    </td>
                    <td>
                      <TodayRiskCell risk={risks.get(athlete.athleteId)!} en={en} />
                    </td>
                    <td className="muted">
                      {summaryGranted ? (
                        (athlete.lastActivityLocalDate ?? "—")
                      ) : (
                        <MaskedValue scopeLabel={consentLabel.activity_summary} />
                      )}
                    </td>
                    <td className="num">
                      {loadGranted ? (
                        formatNumber(athlete.acuteLoadAu ?? 0)
                      ) : (
                        <MaskedValue scopeLabel={consentLabel.training_load} />
                      )}
                    </td>
                    <td className="num">
                      {loadGranted ? formatNumber(athlete.chronicLoadAu ?? 0) : "—"}
                    </td>
                    <td className="num">
                      {!loadGranted
                        ? "—"
                        : athlete.loadRatio === null
                          ? (en ? "Not calculated" : "不計算")
                          : acwrValueText(athlete.loadRatio, en ? "en" : "zh-TW")}
                    </td>
                    <td>
                      {loadGranted && athlete.last14DaysLoad.length > 0 ? (
                        <Sparkline values={athlete.last14DaysLoad} />
                      ) : (
                        <span className="dim">—</span>
                      )}
                    </td>
                    <td>
                      {loadGranted ? (
                        <DataQualityBadge quality={athlete.dataQuality} />
                      ) : (
                        <span className="dim">—</span>
                      )}
                    </td>
                    <td>
                      {injuryGranted ? (
                        athlete.injurySeverityBand ? (
                          <SeverityBadge band={athlete.injurySeverityBand} />
                        ) : (
                          <span className="dim">—</span>
                        )
                      ) : (
                        <MaskedValue scopeLabel={consentLabel.injury_status} />
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </GlassPanel>

      <ul className="co-kpis" aria-label={en ? "Team summary" : "團隊摘要"}>
        <li><span className="co-kpi-n">{coachRoster.length}</span><span className="co-kpi-l">{en ? "Active members" : "有效成員"}</span></li>
        <li><span className="co-kpi-n">{withLoad.length}<small> / {coachRoster.length}</small></span><span className="co-kpi-l">{en ? "Sharing training load" : "已授權訓練負荷"}</span></li>
        <li><span className="co-kpi-n">{withInjury.length}<small> / {coachRoster.length}</small></span><span className="co-kpi-l">{en ? "Sharing body status" : "已授權身體回報"}</span></li>
        <li><span className="co-kpi-n">{flagged.length}</span><span className="co-kpi-l">{en ? "Reported an issue" : "回報有不適"}</span></li>
      </ul>


      <div className={apiConfigured ? undefined : "grid-2"}>
        {/* departedNotice is a fixed illustrative example with no backend
            behind it -- there is no roster-departure endpoint (see
            assignments.py: a departed athlete is indistinguishable from one
            who was never a member, by design, so the server can't even
            answer "who recently left"). Showing it against a live team
            would misrepresent it as this coach's actual roster history, so
            it's demo-mode only. */}
        {!apiConfigured && (
          <Card title={en ? "Recent changes" : "近期異動"}>
            <div className="stack-sm">
              <Row justify="between" gap={3}>
                <Row gap={3}>
                  <Avatar name={departedNotice.name} />
                  <Stack gap={1}>
                    <Text variant="label" as="div">{departedNotice.name}</Text>
                    <Text variant="caption" as="div">
                      {en ? `${formatRelative(departedNotice.leftAtUtc, Date.now(), locale)} · left the team` : `${formatRelative(departedNotice.leftAtUtc, Date.now(), locale)}離開團隊`}
                    </Text>
                  </Stack>
                </Row>
                <Badge>{en ? "Left team" : "已離隊"}</Badge>
              </Row>
              <p className="field-hint">
                {en ? "Athletes are removed from the roster immediately after leaving. Previous assignments remain, and rejoining requires new sharing choices." : "選手離隊後會立即從名單移除，過去的課表指派紀錄仍保留。若重新加入，需要再次確認資料分享範圍。"}
              </p>
              <p className="field-hint is-example">
                {en ? "Illustrative example -- not this team's actual history." : "此為示意範例，非本團隊實際異動紀錄。"}
              </p>
            </div>
          </Card>
        )}

        <Card title={en ? "Why some cells say “Not authorized”" : "為什麼有些格子是「未授權」"}>
          <div className="stack-sm">
            <Text variant="label" as="p" className="co-note-copy">
              {en ? "Each athlete can separately share training summaries, load trends, body status, and private notes. Sharing body status does not also share the original note." : "每位選手可以分別分享訓練摘要、負荷趨勢、身體回報與自述內容。分享身體回報不代表同時分享自述原文。"}
            </Text>
            <p className="field-hint">
              {en ? "The explicit label prevents a coach from confusing missing permission with missing athlete data." : "顯示「未授權」而不是空白，是為了避免教練把「沒有權限看到」誤讀成「選手沒有這筆資料」。"}
            </p>
          </div>
        </Card>
      </div>
    </>
  );
}
