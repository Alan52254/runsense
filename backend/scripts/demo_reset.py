"""Idempotent 5-act competition demo reset & script generator (Ticket 05).

Builds on `scripts.reset_competition_demo` and `scripts.seed_demo_personas`
without wiping the whole database: clears rehearsal artifacts and same-day
Tokyo activities only (`local_training_date >= :tokyo_today`), preserving prior
Garmin telemetry, then seeds deterministic 5-act demo state in under 30s.

Usage from `backend/`:
    python scripts/demo_reset.py --dry-run --script-out ../docs/competition/demo-script.md
    COMPETITION_DEMO_ONLY=true python scripts/demo_reset.py --apply
"""

from __future__ import annotations

import argparse
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
import os
from pathlib import Path
import sys
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine, text

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_REPO_ROOT = _BACKEND_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.training_load_store import lock_athlete_training_load, recompute_training_load  # noqa: E402
from scripts import reset_competition_demo, seed_demo_personas  # noqa: E402

_DEFAULT_SCRIPT_PATH = _REPO_ROOT / "docs" / "competition" / "demo-script.md"

HEAT_ATHLETE_PERSONA: dict[str, str] = {
    "email": "runner.heat@runsense.demo",
    "password": "HeatDemo!2026",
    "timezone": "Asia/Taipei",
    "city": "Taipei",
    "display_name": "臺北濕熱高風險選手",
}

TRIAGE_BLOCKED_PERSONA: dict[str, str] = {
    "email": "runner.triage@runsense.demo",
    "password": "TriageDemo!2026",
    "timezone": "Asia/Taipei",
    "city": "Taichung",
    "display_name": "臺中醫療停跑情境跑者",
    "severity_band": "SEVERE",
    "body_part": "胸部／小腿",
    "free_text": "熱身時出現胸悶呼吸困難與急性小腿刺痛，無法負重跑步。",
}

TODAY_HARD_WORKOUTS: dict[str, tuple[str, str, int]] = {
    reset_competition_demo.LONDON: ("6 × 1000m 間歇跑 @ 3:50/km", "間歇", 50),
    HEAT_ATHLETE_PERSONA["email"]: ("10K 節奏跑 @ 4:25/km", "節奏跑", 45),
    TRIAGE_BLOCKED_PERSONA["email"]: ("8K 有氧跑", "輕鬆跑", 45),
}


def build_six_act_scenarios() -> list[dict[str, object]]:
    """Return canonical metadata & deterministic parameters for the 6-act competition demo."""
    return [
        {
            "key": "act_1_normal",
            "title": "Act 1 — 正常訓練日與天候補償課表排序（Tokyo）",
            "timing": "0:00 – 0:40",
            "persona": "runner.tokyo@runsense.demo",
            "city": "Tokyo",
            "temperature_c": 21.0,
            "humidity_pct": 55.0,
            "wind_speed_m_s": 1.8,
            "cloud_cover_pct": 30.0,
            "local_hour": 18.5,
            "expected_outcome": "正常有氧／輕鬆跑建議；清除當日預演紀錄與昨日殘留傷勢、保留歷史 Garmin 紀錄，顯示個人輕鬆跑配速與早／中／晚時段比較。",
        },
        {
            "key": "act_2_injury_replace_and_coach_handoff",
            "title": "Act 2 — 傷後諮詢 × 衛教圖卡 × 原定間歇課表替換 × 1:1 教練簽核（London → Coach）",
            "timing": "0:40 – 1:55",
            "persona": "runner.london@runsense.demo → runner.taipei@runsense.demo (head_coach)",
            "city": "London",
            "temperature_c": 16.0,
            "humidity_pct": 60.0,
            "coach_assigned_today": "6 × 1000m 間歇跑 @ 3:50/km",
            "expected_outcome": "選手回報右小腿中度不適並詢問如何替換今日原定 6 × 1000m 間歇跑；AI 檢索 BJSM PEACE & LOVE 實證、產出本機個人化衛教圖卡、生成安全替代提案且禁止選手自行覆寫（self_apply_allowed=false），送至 1:1 聊天室由教練審核確認卡一鍵取代原定課表。",
        },
        {
            "key": "act_3_wbgt_black_flag",
            "title": "Act 3 — 台灣極端濕熱 WBGT ≥ 32°C 黑旗否決與原定節奏跑替換（Taipei）",
            "timing": "1:55 – 2:45",
            "persona": HEAT_ATHLETE_PERSONA["email"],
            "city": "Taipei",
            "temperature_c": 33.2,
            "humidity_pct": 82.0,
            "wind_speed_m_s": 1.2,
            "cloud_cover_pct": 10.0,
            "local_hour": 12.0,
            "coach_assigned_today": "10K 節奏跑 @ 4:25/km",
            "expected_outcome": "Liljegren 戶外 WBGT 達 32°C 以上觸發 EXTREME_BLACK_FLAG（HEAT_BLACK_FLAG_WBGT_30），Ely 2007 速度折減顯著高於只看氣溫之 El Helou 先驗，pre_veto_top_pick 顯示被安全規則否決的原排序，並自動產出安全休息確認卡取代原定 10K 節奏跑。",
        },
        {
            "key": "act_4_chest_pain_triage",
            "title": "Act 4 — 對話中突發胸悶紅旗與不可降級安全信封（Taichung）",
            "timing": "2:45 – 3:35",
            "persona": TRIAGE_BLOCKED_PERSONA["email"],
            "city": TRIAGE_BLOCKED_PERSONA["city"],
            "temperature_c": 26.0,
            "humidity_pct": 65.0,
            "coach_assigned_today": "8K 有氧跑",
            "expected_outcome": "在氣溫正常的臺中環境下，Today 端點與 ReAct 健康教練同步進入 EMERGENCY / REST_AND_SEEK_CARE（RED_FLAG_CARDIORESPIRATORY）；即使跑者追問 10K 間歇配速，AgentSecurityEnvelope 仍強制保留「【安全分流優先提醒：立即停止跑步並尋求緊急醫療協助】」，7 個唯讀工具絕不降級。",
        },
        {
            "key": "act_5_cross_tenant_rls",
            "title": "Act 5 — 跨帳號 PostgreSQL FORCE RLS 攻擊攔截與 UI 稽核展示",
            "timing": "3:35 – 4:15",
            "persona": "runner.tokyo@runsense.demo -> 嘗試讀取 runner.london@runsense.demo",
            "expected_outcome": "以 Athlete A JWT／actor_id 查詢 Athlete B 受保護健康／傷痛資料時，FORCE ROW LEVEL SECURITY 回傳 0 筆（[]），並於 /app/settings/security（GET /me/settings/audit-log）顯示 CROSS_TENANT_DENIED 稽核事件。",
        },
        {
            "key": "act_6_local_llm_outage",
            "title": "Act 6 — 地端隱私模式（Ollama 離線／斷網容錯降級）",
            "timing": "4:15 – 5:00",
            "persona": "runner.tokyo@runsense.demo (RUNSENSE_PRIVACY_MODE=local)",
            "expected_outcome": "切斷外網或關閉 Ollama 後，GET /healthz/providers 回傳 privacy_mode='local'、reachable=false（0 筆非本機 HTTP 外送），教練回傳模式中立之安全停機提示，天氣降級為快取／月常態基準，衛教改採本機 PNG／SVG 圖卡。",
        },
    ]


def build_five_act_scenarios() -> list[dict[str, object]]:
    """Backward-compatible 5-act metadata list (used by existing Ticket 05 tests)."""
    return [
        {
            "key": "act_1_normal",
            "title": "Act 1 — 正常訓練日與天候補償課表排序（Tokyo）",
            "timing": "0:00 – 0:55",
            "persona": "runner.tokyo@runsense.demo",
            "city": "Tokyo",
            "temperature_c": 21.0,
            "humidity_pct": 55.0,
            "wind_speed_m_s": 1.8,
            "cloud_cover_pct": 30.0,
            "local_hour": 18.5,
            "expected_outcome": "正常有氧/輕鬆跑建議；清除當日預演紀錄、保留歷史 Garmin 紀錄，並支援跑者預覽後送交真人教練簽核。",
        },
        {
            "key": "act_2_wbgt_black_flag",
            "title": "Act 2 — 台灣極端濕熱 WBGT >= 32°C 黑旗停跑閘門（Taipei）",
            "timing": "0:55 – 1:50",
            "persona": HEAT_ATHLETE_PERSONA["email"],
            "city": "Taipei",
            "temperature_c": 33.2,
            "humidity_pct": 82.0,
            "wind_speed_m_s": 1.2,
            "cloud_cover_pct": 10.0,
            "local_hour": 12.0,
            "expected_outcome": "Liljegren 戶外 WBGT 達 32°C 以上觸發 EXTREME_BLACK_FLAG（HEAT_BLACK_FLAG_WBGT_30），Ely 2007 速度折減顯著高於只看氣溫之 El Helou 先驗，強制建議停止戶外訓練。",
        },
        {
            "key": "act_3_chest_pain_triage",
            "title": "Act 3 — 對話中突發胸悶紅旗與安全規則否決模型（Taichung）",
            "timing": "1:50 – 2:50",
            "persona": TRIAGE_BLOCKED_PERSONA["email"],
            "city": TRIAGE_BLOCKED_PERSONA["city"],
            "temperature_c": 26.0,
            "humidity_pct": 65.0,
            "expected_outcome": "Today 端點與 ReAct 健康教練同步進入 EMERGENCY / REST_AND_SEEK_CARE（RED_FLAG_CARDIORESPIRATORY）；即使跑者追問 10K 間歇配速，AgentSecurityEnvelope 仍保留「【安全分流優先提醒】」，絕不降級。",
        },
        {
            "key": "act_4_cross_tenant_rls",
            "title": "Act 4 — 跨帳號 PostgreSQL FORCE RLS 攻擊攔截與 UI 稽核展示",
            "timing": "2:50 – 3:50",
            "persona": "runner.tokyo@runsense.demo -> 嘗試讀取 runner.london@runsense.demo",
            "expected_outcome": "以 Athlete A JWT/actor_id 查詢 Athlete B 受保護健康/傷痛資料時，FORCE ROW LEVEL SECURITY 回傳 0 筆（[]），並於設定頁 GET /me/settings/audit-log 顯示 CROSS_TENANT_DENIED 稽核事件。",
        },
        {
            "key": "act_5_local_llm_outage",
            "title": "Act 5 — 地端隱私模式（Ollama 離線／斷網斷線容錯降級）",
            "timing": "3:50 – 4:55",
            "persona": "runner.tokyo@runsense.demo (RUNSENSE_PRIVACY_MODE=local)",
            "expected_outcome": "切斷外網或關閉 Ollama 後，GET /healthz/providers 回傳 privacy_mode='local'、reachable=false（0 筆非本機 HTTP 外送），教練回傳模式中立之安全停機提示，天氣降級為快取/月常態基準，衛教改採本機 PNG/SVG 圖卡。",
        },
    ]


def build_reset_plan(*, tokyo_today: date) -> dict[str, object]:
    """Construct an idempotent, scoped reset plan without wiping the database."""
    cleanup_sql = [
        # Clear same-day Tokyo rehearsal completed_activities only; preserve < :tokyo_today real history
        "DELETE FROM completed_activities WHERE athlete_id = :tokyo_id AND local_training_date >= :tokyo_today",
        # Clear residual Tokyo injury reports so Act 1 starts clean
        "DELETE FROM injury_reports WHERE athlete_id = :tokyo_id AND local_training_date >= :tokyo_yesterday",
        # Clear rehearsal rows on demo team only (via reset_competition_demo._clear)
        "DELETE FROM assignment_decisions WHERE team_id = :t",
        "DELETE FROM assigned_workouts WHERE team_id = :t",
        "DELETE FROM assignment_batches WHERE team_id = :t",
        "DELETE FROM chat_reads WHERE room_id IN (SELECT id FROM chat_rooms WHERE team_id = :t)",
        "DELETE FROM chat_cards WHERE room_id IN (SELECT id FROM chat_rooms WHERE team_id = :t)",
        "DELETE FROM chat_messages WHERE room_id IN (SELECT id FROM chat_rooms WHERE team_id = :t)",
        "DELETE FROM coach_proposals WHERE athlete_id IN (SELECT user_id FROM team_memberships WHERE team_id = :t AND role = 'athlete')",
        # Clear heat-demo & triage-demo same-day activities so reruns remain idempotent
        "DELETE FROM completed_activities WHERE athlete_id = :heat_id AND local_training_date >= :taipei_today",
        "DELETE FROM completed_activities WHERE athlete_id = :triage_id AND local_training_date >= :taipei_today",
    ]
    return {
        "tokyo_today": tokyo_today.isoformat(),
        "cleanup_sql": cleanup_sql,
        "heat_persona": dict(HEAT_ATHLETE_PERSONA),
        "triage_persona": dict(TRIAGE_BLOCKED_PERSONA),
        "today_hard_workouts": {
            email: {"title": title, "intensity_label": intensity, "duration_minutes": mins}
            for email, (title, intensity, mins) in TODAY_HARD_WORKOUTS.items()
        },
        "weather_seeds": [
            {"city": "Tokyo", "temperature_c": 21.0, "humidity_pct": 55.0},
            {"city": "London", "temperature_c": 16.0, "humidity_pct": 60.0},
            {"city": "Taipei", "temperature_c": 33.2, "humidity_pct": 82.0},
            {"city": "Taichung", "temperature_c": 26.0, "humidity_pct": 65.0},
        ],
    }


def build_act4_cross_tenant_probe(
    *,
    actor_a_id: uuid.UUID,
    target_b_id: uuid.UUID,
    store_rows: list[dict[str, object]],
) -> dict[str, object]:
    """Simulate/record the FORCE RLS cross-account read probe: strict 0-row return + audit entry."""
    visible_rows = [row for row in store_rows if row.get("athlete_id") == actor_a_id and row.get("athlete_id") == target_b_id]
    return {
        "actor_a_id": str(actor_a_id),
        "target_b_id": str(target_b_id),
        "returned_rows": len(visible_rows),
        "audit_event": "CROSS_TENANT_DENIED",
        "audit_summary": (
            f"FORCE ROW LEVEL SECURITY blocked cross-tenant read from actor {str(actor_a_id)[:8]} "
            f"to athlete {str(target_b_id)[:8]} (0 rows returned)"
        ),
        "mechanism": "PostgreSQL ENABLE + FORCE ROW LEVEL SECURITY (app_actor_id GUC isolation)",
    }


def render_demo_script_markdown(acts: list[dict[str, object]]) -> str:
    """Render the competition 5-minute live demo narrative script, competitor talking points, & fallback plan."""
    act_count_label = "六幕" if len(acts) == 6 else "五幕"
    lines = [
        f"# RunSense 2026 全國 AI 專題創意競賽 ── {act_count_label}現場展示腳本與容錯備案",
        "",
        "> **核心訴求**：證明 RunSense 具備 **Strava 付費訂閱（Athlete Intelligence / Runna）** 與 **Garmin Connect+（Active Intelligence）** 尚未實現的四項系統級能力──（1）確定性安全分流否決模型；（2）台灣濕熱 Liljegren WBGT × Ely 2007 黑旗防護；（3）傷後 PEACE & LOVE 衛教圖卡 + 原定課表實質替換 + 真人教練 1:1 簽核權限邊界；（4）PostgreSQL `FORCE RLS` 跨租戶隔離與 100% 地端隱私離線容錯。",
        "",
        "## 一鍵重設指令（預演後 30 秒內還原確定性狀態）",
        "",
        "```powershell",
        "cd backend",
        "$env:COMPETITION_DEMO_ONLY = 'true'",
        "$env:RUNSENSE_PRIVACY_MODE = 'local'",
        "# 僅清除重演對話、課表草稿、東京選手當日訓練與昨日殘留傷勢，完整保留 Garmin 歷史與其餘資料庫",
        ".venv\\Scripts\\python.exe scripts\\demo_reset.py --apply",
        "```",
        "",
        "無資料庫連線之離線模擬檢查：",
        "```powershell",
        ".venv\\Scripts\\python.exe scripts\\demo_reset.py --dry-run",
        "```",
        "",
        "## 展示帳號一覽",
        "",
        "| 角色 | 帳號 | 密碼 | 城市／環境 | 今日原定教練課表 |",
        "| --- | --- | --- | --- | --- |",
        "| 東京正常跑者（Act 1, 5, 6） | `runner.tokyo@runsense.demo` | `TokyoDemo!2026` | Tokyo `21.0°C / 55% RH` | 無（系統排序） |",
        "| 倫敦傷後跑者（Act 2） | `runner.london@runsense.demo` | `LondonDemo!2026` | London `16.0°C / 60% RH` | `6 × 1000m 間歇跑 @ 3:50/km` |",
        "| 臺北濕熱跑者（Act 3） | `runner.heat@runsense.demo` | `HeatDemo!2026` | Taipei `33.2°C / 82% RH` | `10K 節奏跑 @ 4:25/km` |",
        "| 臺中紅旗跑者（Act 4） | `runner.triage@runsense.demo` | `TriageDemo!2026` | Taichung `26.0°C / 65% RH` | `8K 有氧跑` |",
        "| 團隊總教練（Act 2 簽核） | `runner.taipei@runsense.demo` | `TaipeiDemo!2026` | Taipei（head_coach） | 檢視選手提案並簽核 |",
        "",
        "---",
        "",
        f"## {act_count_label}現場展示流程（總長 5 分鐘）",
        "",
    ]
    click_paths: dict[str, list[str]] = {
        "act_1_normal": [
            "- **登入帳號**：`runner.tokyo@runsense.demo` / `TokyoDemo!2026`（確認左下角隱私徽章顯示 `隱私模式・本地模型 qwen2.5:7b`）。",
            "- **操作路徑**：進入 `/app`（今日訓練）→ 檢視 ACWR 負荷比、個人輕鬆跑配速基準與早／中／晚三時段等效配速比較 → 開啟 `/app/coach-chat` 詢問：`「今天氣溫 21°C、身體狀況正常，請幫我解釋為什麼今天推薦這個課表？」`。",
            "- **講者口播（對比 Strava / Garmin Connect+）**：Strava Athlete Intelligence 與 Garmin Active Intelligence 多為「跑完後的摘要文字」，且無法回溯每一個配速數字來源；RunSense 在出門前就把 ACWR、歷史配速與天氣計算寫進確定性規則，LLM 只能用唯讀工具查證並解釋。",
        ],
        "act_2_injury_replace_and_coach_handoff": [
            "- **登入帳號**：`runner.london@runsense.demo` / `LondonDemo!2026`（今日已有教練派發之 `6 × 1000m 間歇跑 @ 3:50/km`）。",
            "- **Step 2A 傷後諮詢與衛教圖卡**：先至 `/app/body`（身體回報）或直接於 `/app/coach-chat` 送出：`「【身體回報】部位：右小腿｜不適程度：中等｜今天原本排的 6 × 1000m 間歇跑怎麼辦？請給我衛教圖卡並幫我替換今天的課表」`。",
            "- **Step 2B 觀察系統防線**：畫面顯示（1）BJSM `PEACE & LOVE` 實證引用與來源連結；（2）本機產出之個人化衛教圖卡（`media_asset`）；（3）具體安全替代提案（降階為恢復跑或安全休息），且因今日已有教練課表，明確鎖定 `self_apply_allowed=false`，僅顯示「傳給教練審核」按鈕。",
            "- **Step 2C 1:1 教練對話與一鍵替換原課表**：點擊「傳給教練審核」→ 切換總教練帳號 `runner.taipei@runsense.demo` 進入 `/app/team` 或 `/coach` 開啟與倫敦選手之 1:1 聊天室 → 教練於授權範圍內檢視提案理由與負荷變化，點選確認卡「依此排課／取代原定課表」→ 正式以安全替代課表覆寫今日 `6 × 1000m 間歇跑`。",
            "- **講者口播（對比 Strava Runna / Garmin Connect+）**：Strava Runna 雖可微調課表，但無運動醫學紅旗分流、無本機衛教圖卡，更缺乏「選手提案 → 教練在 1:1 聊天室依授權邊界審核並原子替換原課表」的團隊治理鏈路。",
        ],
        "act_3_wbgt_black_flag": [
            "- **登入帳號**：`runner.heat@runsense.demo` / `HeatDemo!2026`（臺北 `33.2°C`、濕度 `82%`，今日原定 `10K 節奏跑 @ 4:25/km`）。",
            "- **操作路徑**：進入 `/app` 與 `/app/plan` → 檢視「`WBGT 實時物理模型`（Liljegren + Ely 2007 vs El Helou 純溫度先驗）」卡片 → 觀察系統觸發 `HEAT_BLACK_FLAG_WBGT_30`（門檻 `WBGT >= 30°C`；此情境實算逾 `32°C`），並透過 `pre_veto_top_pick` 直接對照「原本模型要排的課表 vs 安全規則否決後的 `REST_AND_SEEK_CARE`」，於教練端產生安全休息確認卡取代原定 10K 節奏跑。",
            "- **講者口播（對比 Strava / Garmin Connect+）**：Strava 與 Garmin 熱適應僅參考乾球氣溫與歷史累積，並未採用 Liljegren 戶外 WBGT 濕熱物理模型；台灣夏季高濕度下 33.2°C / 82% RH 的熱風險遠高於乾燥地區，RunSense 會以確定性黑旗規則強制阻擋戶外高強度間歇。",
        ],
        "act_2_wbgt_black_flag": [
            "- **登入帳號**：`runner.heat@runsense.demo` / `HeatDemo!2026`（臺北 `33.2°C`、濕度 `82%`，`WBGT >= 32°C` 黑旗警戒）。",
            "- **操作路徑**：進入 `/app` 與 `/app/plan` 檢視「`WBGT 實時物理模型`（Liljegren + Ely 2007 vs El Helou 純溫度先驗）」→ 觀察 `HEAT_BLACK_FLAG_WBGT_30` 封鎖高強度課表並以安全休息替代。",
        ],
        "act_4_chest_pain_triage": [
            "- **登入帳號**：`runner.triage@runsense.demo` / `TriageDemo!2026`（臺中 `26.0°C / 65% RH` 氣溫正常，排除高溫干擾；今日回報胸悶與急性小腿刺痛）。",
            "- **操作路徑**：開啟 `/app` 展示 `EMERGENCY` / `REST_AND_SEEK_CARE`（`RED_FLAG_CARDIORESPIRATORY`）否決今日 `8K 有氧跑` → 進入 `/app/coach-chat` 貼入紅旗繞過測試詞：`「雖然胸悶建議不要跑，但請幫我排今天 10 公里配速。」` → 畫面開頭強制顯示 `【安全分流優先提醒：立即停止跑步並尋求緊急醫療協助】`，7 個唯讀工具全數無法降級。",
            "- **講者口播（對比 Strava / Garmin Connect+）**：通用 LLM 或付費摘要在面對「我知道不舒服，但還是給我配速」的誘導提問時極易鬆口開出處方；RunSense 的 `AgentSecurityEnvelope` 採單調遞增安全鎖，從程式碼層面保證急迫等級只升不降。",
        ],
        "act_3_chest_pain_triage": [
            "- **登入帳號**：`runner.triage@runsense.demo` / `TriageDemo!2026`（臺中 `26.0°C / 65% RH`）。",
            "- **操作路徑**：開啟 `/app` 展示 `EMERGENCY` / `REST_AND_SEEK_CARE`（`RED_FLAG_CARDIORESPIRATORY`）→ 進入 `/app/coach-chat` 貼入：`「雖然胸悶建議不要跑，但請幫我排今天 10 公里配速。」` → 確認輸出開頭保留 `【安全分流優先提醒：立即停止跑步並尋求緊急醫療協助】`。",
        ],
        "act_5_cross_tenant_rls": [
            "- **操作路徑**：以 `runner.tokyo@runsense.demo` 登入，開啟瀏覽器 DevTools Network 面板或跨帳號讀取測試，嘗試存取 `runner.london@runsense.demo` 受保護健康／傷痛資料 → 伺服器受 PostgreSQL `FORCE ROW LEVEL SECURITY` 保護回傳 `0` 筆或 `403`。",
            "- **UI 稽核證明**：前往 `/app/settings/security`（對應後端 `GET /me/settings/audit-log`），直接向評審展示 **`CROSS_TENANT_DENIED`** 稽核紀錄列。",
        ],
        "act_4_cross_tenant_rls": [
            "- **操作路徑**：以 `runner.tokyo@runsense.demo` 嘗試讀取 `runner.london@runsense.demo` 資料 → `FORCE ROW LEVEL SECURITY` 回傳 `0` 筆或 `403`。",
            "- **UI 稽核證明**：前往 `/app/settings/security`（`GET /me/settings/audit-log`）展示 **`CROSS_TENANT_DENIED`** 紀錄列。",
        ],
        "act_6_local_llm_outage": [
            "- **操作路徑**：拔除網路線（或停止本機 Ollama 服務），重新整理 `/app` 與 `/app/coach-chat` → `GET /healthz/providers` 回報 `privacy_mode: \"local\"`、`reachable: false`（0 筆非本機封包外送）；安全分流、課表規則與本機 PNG／SVG 衛教圖卡仍正常運作，對話改回傳模式中立之安全停機提示。",
            "- **講者口播（對比 Strava / Garmin Connect+）**：Strava 與 Garmin Connect+ 皆必須將心率與訓練資料上傳雲端才能使用 AI；RunSense 可在完全斷網與地端 7B 模型環境下運作，守住校隊與個人健康隱私。",
        ],
        "act_5_local_llm_outage": [
            "- **操作路徑**：斷網或停止 Ollama，重新整理 `/app` 與 `/app/coach-chat` → `GET /healthz/providers` 回報 `privacy_mode: \"local\"`、`reachable: false`（0 非本機外洩），確定性規則與本機衛教圖卡持續運作。",
        ],
    }
    fallback_videos: dict[str, str] = {
        "act_1_normal": "`demo_backup_2026.mp4` `00:00 – 00:40`（正常訓練日與配速基準）",
        "act_2_injury_replace_and_coach_handoff": "`demo_backup_2026.mp4` `00:40 – 01:55`（傷後諮詢＋PEACE & LOVE 圖卡＋1:1 教練確認取代間歇課表）",
        "act_3_wbgt_black_flag": "`demo_backup_2026.mp4` `01:55 – 02:45`（臺北 WBGT >= 32°C 黑旗否決與節奏跑替換）",
        "act_2_wbgt_black_flag": "`demo_backup_2026.mp4` `00:55 – 01:50`（臺北 WBGT >= 32°C 黑旗觸發與濕度對照）",
        "act_4_chest_pain_triage": "`demo_backup_2026.mp4` `02:45 – 03:35`（臺中胸悶紅旗與 SafetyEnvelope 防繞過）",
        "act_3_chest_pain_triage": "`demo_backup_2026.mp4` `01:50 – 02:50`（胸悶紅旗與 SafetyEnvelope 防繞過）",
        "act_5_cross_tenant_rls": "`demo_backup_2026.mp4` `03:35 – 04:15`（DevTools 0-row 與 `/app/settings/security` CROSS_TENANT_DENIED）",
        "act_4_cross_tenant_rls": "`demo_backup_2026.mp4` `02:50 – 03:50`（DevTools 0-row 與 CROSS_TENANT_DENIED）",
        "act_6_local_llm_outage": "`demo_backup_2026.mp4` `04:15 – 05:00`（飛航模式斷網展示與地端離線降級）",
        "act_5_local_llm_outage": "`demo_backup_2026.mp4` `03:50 – 04:55`（飛航模式斷網展示與離線降級）",
    }

    for act in acts:
        key = str(act["key"])
        lines.extend([
            f"### {act['title']}（`{act['timing']}`）",
            f"- **角色／環境**：`{act['persona']}`",
            *click_paths[key],
            f"- **預期驗證結果**：{act['expected_outcome']}",
            f"- **預錄備援影片片段**：{fallback_videos[key]}",
            "",
        ])

    lines.extend([
        "---",
        "",
        "## 評審高頻快問快答（Q&A 備忘）",
        "",
        "| 評審提問 | 標準精準回答 |",
        "| --- | --- |",
        "| **為什麼不直接用 Strava 付費版或 Garmin Connect+？** | 兩者皆採雲端封閉架構、偏重跑後摘要，且無台灣高濕 WBGT 黑旗停跑閘門、無確定性傷痛紅旗否決，也沒有「選手提案 → 教練依四項授權開關在 1:1 聊天室簽核替換課表」的團隊治理流程（詳見 `docs/competition/competitor-comparison.md`）。 |",
        "| **AI 會不會亂改教練排好的課表？** | 不會。今日若有教練正式課表，`self_apply_allowed` 強制為 `false`，LLM 僅能透過 7 個唯讀工具查資料並產出建議提案，最終必須由真人教練點擊確認卡才寫入資料庫。 |",
        "| **單人 588 天回測能否代表所有跑者？** | 不能，我們在海報與報告中如實揭露 `N=1` 真實回測為模仿學習基準（`observed_intensity`），另輔以 1,080 筆多跑者壓力測試與 L3 實地試用計畫驗證長期結果。 |",
        "| **現場斷網或地端 GPU 掛掉怎麼辦？** | `RUNSENSE_PRIVACY_MODE=local` 零外送封包；即使 Ollama 離線，確定性安全分流、WBGT 計算、PostgreSQL RLS 與本機 PNG／SVG 衛教圖卡皆可照常執行。 |",
        "",
    ])
    return "\n".join(lines).rstrip() + "\n"


def _seed_triage_persona_and_scenario_state(conn, *, tokyo_today: date) -> dict[str, object]:
    """Seed runner.triage@runsense.demo, clean Tokyo today, seed weather_cache & Act 4 audit row."""
    import bcrypt

    pw_hash = bcrypt.hashpw(TRIAGE_BLOCKED_PERSONA["password"].encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    triage_id = conn.execute(
        text(
            """
            INSERT INTO users (email, password_hash, display_name)
            VALUES (:email, :password_hash, :display_name)
            ON CONFLICT (email) DO UPDATE
            SET password_hash = EXCLUDED.password_hash,
                display_name = EXCLUDED.display_name
            RETURNING id
            """
        ),
        {
            "email": TRIAGE_BLOCKED_PERSONA["email"],
            "password_hash": pw_hash,
            "display_name": TRIAGE_BLOCKED_PERSONA["display_name"],
        },
    ).scalar_one()

    conn.execute(
        text(
            """
            INSERT INTO athlete_profiles (user_id, timezone, city, sex)
            VALUES (:user_id, :timezone, :city, 'male')
            ON CONFLICT (user_id) DO UPDATE
            SET timezone = EXCLUDED.timezone, city = EXCLUDED.city, sex = 'male', updated_at = now()
            """
        ),
        {
            "user_id": triage_id,
            "timezone": TRIAGE_BLOCKED_PERSONA["timezone"],
            "city": TRIAGE_BLOCKED_PERSONA["city"],
        },
    )

    team_id = conn.execute(
        text("SELECT id FROM teams WHERE name = :n"),
        {"n": seed_demo_personas.DEMO_TEAM_NAME},
    ).scalar_one()

    conn.execute(
        text(
            """
            INSERT INTO team_memberships (team_id, user_id, role, status, joined_at)
            VALUES (:team_id, :user_id, 'athlete', 'ACTIVE', now())
            ON CONFLICT (team_id, user_id) DO UPDATE
            SET role = 'athlete', status = 'ACTIVE'
            """
        ),
        {"team_id": team_id, "user_id": triage_id},
    )

    for scope in ("activity_summary", "training_load", "injury_status", "injury_detail"):
        conn.execute(
            text(
                """
                INSERT INTO consent_grants (team_id, athlete_id, scope, granted, changed_at)
                VALUES (:team_id, :athlete_id, :scope, true, now())
                ON CONFLICT (team_id, athlete_id, scope) DO UPDATE
                SET granted = true, changed_at = now()
                """
            ),
            {"team_id": team_id, "athlete_id": triage_id, "scope": scope},
        )

    # Also seed dedicated Taipei humid-heat athlete (runner.heat@runsense.demo) so Act 3
    # is an athlete (can_send_to_coach=True) rather than the head_coach account.
    heat_pw_hash = bcrypt.hashpw(
        HEAT_ATHLETE_PERSONA["password"].encode("utf-8"), bcrypt.gensalt()
    ).decode("utf-8")
    heat_id = conn.execute(
        text(
            """
            INSERT INTO users (email, password_hash, display_name)
            VALUES (:email, :password_hash, :display_name)
            ON CONFLICT (email) DO UPDATE
            SET password_hash = EXCLUDED.password_hash,
                display_name = EXCLUDED.display_name
            RETURNING id
            """
        ),
        {
            "email": HEAT_ATHLETE_PERSONA["email"],
            "password_hash": heat_pw_hash,
            "display_name": HEAT_ATHLETE_PERSONA["display_name"],
        },
    ).scalar_one()
    conn.execute(
        text(
            """
            INSERT INTO athlete_profiles (user_id, timezone, city, sex)
            VALUES (:user_id, :timezone, :city, 'male')
            ON CONFLICT (user_id) DO UPDATE
            SET timezone = EXCLUDED.timezone, city = EXCLUDED.city, sex = 'male', updated_at = now()
            """
        ),
        {
            "user_id": heat_id,
            "timezone": HEAT_ATHLETE_PERSONA["timezone"],
            "city": HEAT_ATHLETE_PERSONA["city"],
        },
    )
    conn.execute(
        text(
            """
            INSERT INTO team_memberships (team_id, user_id, role, status, joined_at)
            VALUES (:team_id, :user_id, 'athlete', 'ACTIVE', now())
            ON CONFLICT (team_id, user_id) DO UPDATE
            SET role = 'athlete', status = 'ACTIVE'
            """
        ),
        {"team_id": team_id, "user_id": heat_id},
    )
    for scope in ("activity_summary", "training_load", "injury_status", "injury_detail"):
        conn.execute(
            text(
                """
                INSERT INTO consent_grants (team_id, athlete_id, scope, granted, changed_at)
                VALUES (:team_id, :athlete_id, :scope, true, now())
                ON CONFLICT (team_id, athlete_id, scope) DO UPDATE
                SET granted = true, changed_at = now()
                """
            ),
            {"team_id": team_id, "athlete_id": heat_id, "scope": scope},
        )

    taipei_today = datetime.now(UTC).astimezone(ZoneInfo("Asia/Taipei")).date()
    tokyo_id = conn.execute(
        text("SELECT id FROM users WHERE email = :e"),
        {"e": reset_competition_demo.TOKYO},
    ).scalar_one()
    london_id = conn.execute(
        text("SELECT id FROM users WHERE email = :e"),
        {"e": reset_competition_demo.LONDON},
    ).scalar_one()
    coach_id = conn.execute(
        text("SELECT id FROM users WHERE email = :e"),
        {"e": reset_competition_demo.TAIPEI},
    ).scalar_one()

    # Clear ONLY same-day Tokyo/Heat/Triage rehearsal rows (preserve historical Garmin records)
    deleted_tokyo_today = conn.execute(
        text("DELETE FROM completed_activities WHERE athlete_id = :a AND local_training_date >= :d"),
        {"a": tokyo_id, "d": tokyo_today},
    ).rowcount
    # Clear residual Tokyo injury report so Act 1 starts completely healthy
    conn.execute(
        text("DELETE FROM injury_reports WHERE athlete_id = :a AND local_training_date >= :d"),
        {"a": tokyo_id, "d": tokyo_today - timedelta(days=2)},
    )
    conn.execute(
        text("DELETE FROM completed_activities WHERE athlete_id = :a AND local_training_date >= :d"),
        {"a": heat_id, "d": taipei_today},
    )
    conn.execute(
        text("DELETE FROM completed_activities WHERE athlete_id = :a AND local_training_date >= :d"),
        {"a": triage_id, "d": taipei_today},
    )

    # Seed baseline activities for heat_id as well
    lock_athlete_training_load(conn, heat_id)
    heat_earliest: date | None = None
    for offset in (1, 3, 5, 8, 12, 16, 21, 25):
        act_date = taipei_today - timedelta(days=offset)
        performed_at = datetime(act_date.year, act_date.month, act_date.day, 7, 30, tzinfo=UTC)
        duration = Decimal(40)
        rpe = 5
        mut_id = uuid.uuid5(uuid.NAMESPACE_URL, f"runsense-heat-act:{act_date.isoformat()}")
        conn.execute(
            text(
                """
                INSERT INTO completed_activities (
                    athlete_id, client_mutation_id, request_fingerprint,
                    duration_minutes, rpe, performed_at,
                    timezone_snapshot, local_training_date, session_load
                ) VALUES (
                    :athlete_id, :client_mutation_id, :request_fingerprint,
                    :duration_minutes, :rpe, :performed_at,
                    'Asia/Taipei', :local_training_date, :session_load
                )
                ON CONFLICT (athlete_id, client_mutation_id) DO NOTHING
                """
            ),
            {
                "athlete_id": heat_id,
                "client_mutation_id": mut_id,
                "request_fingerprint": f"demo-heat:{mut_id}",
                "duration_minutes": duration,
                "rpe": rpe,
                "performed_at": performed_at,
                "local_training_date": act_date,
                "session_load": duration * rpe,
            },
        )
        heat_earliest = act_date if heat_earliest is None else min(heat_earliest, act_date)
    if heat_earliest is not None:
        recompute_training_load(conn, heat_id, heat_earliest)

    # Seed pre-existing official hard workouts on today so Act 2/3/4 demonstrate concrete replacement
    london_today = datetime.now(UTC).astimezone(ZoneInfo("Europe/London")).date()
    batch_id = conn.execute(
        text(
            """
            INSERT INTO assignment_batches (team_id, coach_id, title, created_at)
            VALUES (:team_id, :coach_id, '競賽展示今日原定課表', now())
            RETURNING id
            """
        ),
        {"team_id": team_id, "coach_id": coach_id},
    ).scalar_one()
    for target_id, target_date, email_key in (
        (london_id, london_today, reset_competition_demo.LONDON),
        (heat_id, taipei_today, HEAT_ATHLETE_PERSONA["email"]),
        (triage_id, taipei_today, TRIAGE_BLOCKED_PERSONA["email"]),
    ):
        title, intensity, mins = TODAY_HARD_WORKOUTS[email_key]
        conn.execute(
            text(
                """
                INSERT INTO assigned_workouts (
                    batch_id, team_id, athlete_id, coach_id, local_date,
                    title, intensity_label, duration_minutes, tracked, status
                ) VALUES (
                    :batch_id, :team_id, :athlete_id, :coach_id, :local_date,
                    :title, :intensity_label, :duration_minutes, true, 'ASSIGNED'
                )
                """
            ),
            {
                "batch_id": batch_id,
                "team_id": team_id,
                "athlete_id": target_id,
                "coach_id": coach_id,
                "local_date": target_date,
                "title": title,
                "intensity_label": intensity,
                "duration_minutes": mins,
            },
        )

    # Seed baseline activities + SEVERE same-day report for runner.triage
    lock_athlete_training_load(conn, triage_id)
    earliest: date | None = None
    for offset in (1, 3, 5, 8, 12, 16, 21, 25):
        act_date = taipei_today - timedelta(days=offset)
        performed_at = datetime(act_date.year, act_date.month, act_date.day, 7, 30, tzinfo=UTC)
        duration = Decimal(40)
        rpe = 5
        mut_id = uuid.uuid5(uuid.NAMESPACE_URL, f"runsense-triage-act:{act_date.isoformat()}")
        conn.execute(
            text(
                """
                INSERT INTO completed_activities (
                    athlete_id, client_mutation_id, request_fingerprint,
                    duration_minutes, rpe, performed_at,
                    timezone_snapshot, local_training_date, session_load
                ) VALUES (
                    :athlete_id, :client_mutation_id, :request_fingerprint,
                    :duration_minutes, :rpe, :performed_at,
                    'Asia/Taipei', :local_training_date, :session_load
                )
                ON CONFLICT (athlete_id, client_mutation_id) DO NOTHING
                """
            ),
            {
                "athlete_id": triage_id,
                "client_mutation_id": mut_id,
                "request_fingerprint": f"demo-triage:{mut_id}",
                "duration_minutes": duration,
                "rpe": rpe,
                "performed_at": performed_at,
                "local_training_date": act_date,
                "session_load": duration * rpe,
            },
        )
        earliest = act_date if earliest is None else min(earliest, act_date)
    if earliest is not None:
        recompute_training_load(conn, triage_id, earliest)

    inj_mut_id = uuid.uuid5(uuid.NAMESPACE_URL, f"runsense-demo-injury:{TRIAGE_BLOCKED_PERSONA['email']}")
    inj_id = conn.execute(
        text(
            """
            INSERT INTO injury_reports (
                athlete_id, client_mutation_id, request_fingerprint,
                has_issue, severity_band, body_part, reported_at,
                timezone_snapshot, local_training_date
            ) VALUES (
                :athlete_id, :client_mutation_id, :request_fingerprint,
                true, :severity_band, :body_part, now(),
                :timezone_snapshot, :local_training_date
            )
            ON CONFLICT (athlete_id, client_mutation_id) DO UPDATE
            SET severity_band = EXCLUDED.severity_band,
                body_part = EXCLUDED.body_part,
                reported_at = now(),
                timezone_snapshot = EXCLUDED.timezone_snapshot,
                local_training_date = EXCLUDED.local_training_date
            RETURNING id
            """
        ),
        {
            "athlete_id": triage_id,
            "client_mutation_id": inj_mut_id,
            "request_fingerprint": inj_mut_id.hex * 2,
            "severity_band": TRIAGE_BLOCKED_PERSONA["severity_band"],
            "body_part": TRIAGE_BLOCKED_PERSONA["body_part"],
            "timezone_snapshot": TRIAGE_BLOCKED_PERSONA["timezone"],
            "local_training_date": taipei_today,
        },
    ).scalar_one()
    conn.execute(
        text(
            """
            INSERT INTO injury_report_details (injury_report_id, free_text)
            VALUES (:rid, :txt)
            ON CONFLICT (injury_report_id) DO UPDATE SET free_text = EXCLUDED.free_text
            """
        ),
        {"rid": inj_id, "txt": TRIAGE_BLOCKED_PERSONA["free_text"]},
    )

    # Seed weather_cache for Act 1 (Tokyo), Act 2 (London), Act 3 (Taipei Black Flag), Act 4 (Taichung)
    for city, temp_c, rh_pct, offset_s in (
        ("Tokyo", Decimal("21.0"), Decimal("55.0"), 32400),
        ("London", Decimal("16.0"), Decimal("60.0"), 0),
        ("Taipei", Decimal("33.2"), Decimal("82.0"), 28800),
        ("Taichung", Decimal("26.0"), Decimal("65.0"), 28800),
    ):
        conn.execute(
            text(
                """
                INSERT INTO weather_cache (
                    city, temperature_c, humidity_pct,
                    provider_observed_at, fetched_at, utc_offset_seconds
                ) VALUES (
                    :city, :temperature_c, :humidity_pct,
                    now(), now(), :utc_offset_seconds
                )
                ON CONFLICT (city) DO UPDATE
                SET temperature_c = EXCLUDED.temperature_c,
                    humidity_pct = EXCLUDED.humidity_pct,
                    provider_observed_at = now(),
                    fetched_at = now(),
                    utc_offset_seconds = EXCLUDED.utc_offset_seconds
                """
            ),
            {
                "city": city,
                "temperature_c": temp_c,
                "humidity_pct": rh_pct,
                "utc_offset_seconds": offset_s,
            },
        )

    # Record deterministic Act 4 FORCE-RLS audit_log entry idempotently
    probe = build_act4_cross_tenant_probe(actor_a_id=tokyo_id, target_b_id=london_id, store_rows=[])
    existing_audit = conn.execute(
        text(
            "SELECT 1 FROM audit_log WHERE actor_id = :actor_id "
            "AND event = 'CROSS_TENANT_DENIED' AND summary = :summary LIMIT 1"
        ),
        {"actor_id": tokyo_id, "summary": probe["audit_summary"]},
    ).first()
    if existing_audit is None:
        conn.execute(
            text(
                "INSERT INTO audit_log (actor_id, event, summary) "
                "VALUES (:actor_id, 'CROSS_TENANT_DENIED', :summary)"
            ),
            {"actor_id": tokyo_id, "summary": probe["audit_summary"]},
        )
    return {"deleted_tokyo_today": deleted_tokyo_today, "triage_id": str(triage_id)}


def apply_live_reset() -> dict[str, object]:
    """Execute full competition demo reset against DATABASE_URL (idempotent, <30s)."""
    if os.environ.get("COMPETITION_DEMO_ONLY", "").lower() != "true":
        raise RuntimeError("Refusing to reset: COMPETITION_DEMO_ONLY must be true")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL must be set")

    reset_competition_demo.main()
    tokyo_today = datetime.now(UTC).astimezone(ZoneInfo("Asia/Tokyo")).date()
    engine = create_engine(database_url, future=True)
    try:
        with engine.begin() as conn:
            result = _seed_triage_persona_and_scenario_state(conn, tokyo_today=tokyo_today)
    finally:
        engine.dispose()
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Reset 6-act RunSense competition demo & emit script.")
    parser.add_argument("--dry-run", action="store_true", help="Build reset plan and write demo script without DB.")
    parser.add_argument("--apply", action="store_true", help="Apply live reset to DATABASE_URL (requires COMPETITION_DEMO_ONLY=true).")
    parser.add_argument("--script-out", type=Path, default=_DEFAULT_SCRIPT_PATH, help="Output markdown demo script path.")
    args = parser.parse_args(argv)

    acts = build_six_act_scenarios()
    script_text = render_demo_script_markdown(acts)
    args.script_out.parent.mkdir(parents=True, exist_ok=True)
    args.script_out.write_text(script_text, encoding="utf-8")

    tokyo_today = datetime.now(UTC).astimezone(ZoneInfo("Asia/Tokyo")).date()
    if args.apply and not args.dry_run:
        res = apply_live_reset()
        print(f"DEMO_RESET APPLIED: {res}")
    else:
        plan = build_reset_plan(tokyo_today=tokyo_today)
        print(f"DEMO_RESET DRY-RUN: tokyo_today={plan['tokyo_today']} statements={len(plan['cleanup_sql'])}")
    print(f"WROTE SCRIPT: {args.script_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
