"""Vertical-slice TDD coverage for post-injury consultation, concrete plan replacement,
1:1 coach confirmation cards, WBGT schedule adjustment, and pre-veto visibility.
"""

from __future__ import annotations

import contextlib
from datetime import date, datetime, timezone
import json
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.clock import FixedClock
from app.coach_consultation import (
    ConsultationFacts,
    RecentActivitySummary,
    RecentTrainingSummary,
)
from app.injury_guidance import EvidencePassage
from app.plan_scenario import AthleteFacts
from app.routes import guidance as guidance_routes
from app.routes.activities import get_current_actor_provider, get_profile_timezone_provider
from app.safety_triage import TriageDecision, TriageUrgency


def _parse_sse_events(body: str) -> list[dict]:
    events: list[dict] = []
    for line in body.splitlines():
        if not line.startswith("data: "):
            continue
        raw = line[len("data: ") :].strip()
        if not raw or raw == "[DONE]":
            continue
        events.append(json.loads(raw))
    return events


def test_extract_explicit_scenario_facts_parses_injury_heat_and_minutes() -> None:
    from app.coach_proposal import extract_explicit_scenario_facts

    inj = extract_explicit_scenario_facts(
        [{"role": "user", "content": "【身體回報】部位：右小腿｜不適程度：中等｜今天原本排的間歇課表怎麼辦？"}]
    )
    assert inj is not None
    assert inj["reported_body_part"] == "右小腿"
    assert inj["reported_severity_band"] == "MODERATE"

    heat = extract_explicit_scenario_facts(
        [{"role": "user", "content": "今天台北 33.2°C、濕度 82%，我只有 30 分鐘，能怎麼調整課表？"}]
    )
    assert heat is not None
    assert heat["temperature_c"] == 33.2
    assert heat["humidity_pct"] == 82.0
    assert heat["available_minutes"] == 30

    plain = extract_explicit_scenario_facts(
        [{"role": "user", "content": "請問跑步後應該隔多久喝水比較好？"}]
    )
    assert plain is None


def test_stream_chat_emits_proposal_media_card_and_offline_safety_banner(monkeypatch) -> None:
    monkeypatch.setenv("RUNSENSE_PRIVACY_MODE", "local")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    athlete_id = uuid.uuid4()
    proposal_id = uuid.uuid4()
    today = date(2026, 12, 14)

    class _Actor:
        def get_current_actor_id(self) -> str:
            return str(athlete_id)

    class _Tz:
        def get_profile_timezone(self, actor_id: str) -> str:
            return "Asia/Taipei"

    @contextlib.contextmanager
    def _fake_txn(_conn, _actor):
        yield object()

    def _build_facts(
        *,
        triage_urgency: TriageUrgency | None,
        severity: str | None,
        part: str | None,
        running: bool,
    ) -> ConsultationFacts:
        return ConsultationFacts(
            local_date=today,
            observation_days=28,
            acute_load=420.0,
            chronic_load=350.0,
            load_ratio=1.2,
            temperature_c=24.0,
            humidity_pct=65.0,
            weather_state="CACHED",
            body_part=part,
            severity_band=severity,
            has_self_reported_issue=bool(severity),
            triage_decision=(
                TriageDecision(
                    urgency=triage_urgency,
                    running_allowed=running,
                    immediate_next_step=(
                        "減量改恢復跑或休息觀察" if running else "立即停止跑步並尋求醫療評估"
                    ),
                    rule_version="safety-triage-v1",
                    matched_rule_ids=(
                        ("CALF_MODERATE_LOAD_REDUCE",)
                        if running
                        else ("RED_FLAG_CARDIORESPIRATORY",)
                    ),
                )
                if triage_urgency is not None
                else None
            ),
            city="Taipei",
            recent_training=RecentTrainingSummary(
                window_days=28,
                activity_count=12,
                total_distance_km=84.0,
                total_duration_minutes=450,
                average_heart_rate_bpm=148,
                average_cadence_spm=176,
                recent_activities=(
                    RecentActivitySummary(
                        local_training_date=today,
                        distance_km=8.0,
                        duration_minutes=45,
                        average_heart_rate_bpm=150,
                        average_cadence_spm=176,
                        rpe=5,
                    ),
                ),
            ),
            evidence=(
                EvidencePassage(
                    evidence_id="bjsm-peace-and-love",
                    title="Soft-tissue injuries simply need PEACE & LOVE",
                    publisher="BJSM",
                    text="急性期採 PEACE，後續以負荷循序復健 LOVE。",
                    source_url="https://bjsm.bmj.com/content/54/2/72",
                    revision_date="2020-01-01",
                    license_or_provenance="BJSM Open Summary",
                    corpus_version="sports-medicine-v1",
                ),
            ),
        )

    state = {"mode": "moderate"}

    class _FakeConsultation:
        def __init__(self, **kwargs):
            pass

        def assemble(self, req):
            if state["mode"] == "moderate":
                return _build_facts(
                    triage_urgency=TriageUrgency.SELF_CARE_NEXT_STEP,
                    severity="MODERATE",
                    part="右小腿",
                    running=True,
                )
            return _build_facts(
                triage_urgency=TriageUrgency.EMERGENCY,
                severity="SEVERE",
                part="胸部",
                running=False,
            )

    class _FakePlanService:
        def __init__(self, conn, clock):
            pass

        def consultation_inputs(self, tx, aid, on_date):
            facts = AthleteFacts(
                local_date=today,
                observation_days=28,
                acute_load=420.0,
                chronic_load=350.0,
                temperature_c=24.0,
                humidity_pct=65.0,
                weather_state="CACHED",
                reported_body_part="右小腿" if state["mode"] == "moderate" else "胸部",
                reported_severity_band="MODERATE" if state["mode"] == "moderate" else "SEVERE",
                triage_urgency=(
                    TriageUrgency.SELF_CARE_NEXT_STEP
                    if state["mode"] == "moderate"
                    else TriageUrgency.EMERGENCY
                ),
                city="Taipei",
                sex="female",
                climate_reference_c=20.0,
                baseline_easy_pace_s_per_km=330.0,
            )
            return facts, None

    monkeypatch.setattr(guidance_routes, "actor_transaction", _fake_txn)
    monkeypatch.setattr(guidance_routes, "CoachConsultation", _FakeConsultation)
    monkeypatch.setattr(guidance_routes, "GraphEvidenceReader", lambda tx: None)
    monkeypatch.setattr(guidance_routes, "TrainingPlanService", _FakePlanService)
    monkeypatch.setattr(
        guidance_routes, "coach_assigned_titles", lambda *a: ["6 × 1000m 間歇跑 @ 3:50/km"]
    )
    monkeypatch.setattr(guidance_routes, "recent_outcomes", lambda *a: [])
    monkeypatch.setattr(guidance_routes, "get_latest_wellness", lambda *a, **k: None)
    monkeypatch.setattr(guidance_routes, "_latest_injury_free_text", lambda *a: None)
    monkeypatch.setattr(
        guidance_routes,
        "_latest_fit_analysis",
        lambda *a: {"signature": "HEART_RATE_DRIFT", "metrics": {}},
    )
    monkeypatch.setattr(guidance_routes, "easy_pace", lambda *a: {"s_per_km": 330})
    monkeypatch.setattr(guidance_routes, "record_proposal", lambda *a: proposal_id)
    monkeypatch.setattr(guidance_routes, "can_send_to_coach", lambda *a: True)

    app = FastAPI()
    app.include_router(guidance_routes.router)
    app.dependency_overrides[get_current_actor_provider] = lambda: _Actor()
    app.dependency_overrides[get_profile_timezone_provider] = lambda: _Tz()
    app.dependency_overrides[guidance_routes.get_clock] = lambda: FixedClock(
        datetime(2026, 12, 14, 2, 0, tzinfo=timezone.utc)
    )
    app.dependency_overrides[guidance_routes.get_connection] = lambda: object()

    client = TestClient(app)

    # Scenario A: moderate calf discomfort + media card + concrete replacement proposal
    resp_a = client.post(
        "/guidance/chat/stream",
        json={
            "messages": [
                {
                    "role": "user",
                    "content": "【身體回報】部位：右小腿｜不適程度：中等｜請給我衛教圖卡並幫我替換今天的課表",
                }
            ],
            "body_part": "右小腿",
            "severity_band": "MODERATE",
        },
    )
    assert resp_a.status_code == 200
    events_a = _parse_sse_events(resp_a.text)
    proposal_ev = next((e["proposal"] for e in events_a if "proposal" in e), None)
    media_ev = next((e["media_asset"] for e in events_a if "media_asset" in e), None)
    trace_ev = next((e["agent_trace"] for e in events_a if "agent_trace" in e), None)

    assert proposal_ev is not None
    assert proposal_ev["self_apply_allowed"] is False
    assert proposal_ev["can_send_to_coach"] is True
    assert proposal_ev["facts"]["reported_severity_band"] == "MODERATE"
    assert proposal_ev["wbgt_c"] is not None
    assert proposal_ev["candidates"][0]["workout_type"] in {"REST_DAY", "RECOVERY_RUN"}
    assert media_ev is not None and media_ev["download_url"].startswith("/guidance/media/")
    assert trace_ev is not None and any(step["action"] == "generate_health_media" for step in trace_ev)

    # Scenario B: emergency chest pain red flag -> immediate deterministic safety banner
    state["mode"] = "emergency"
    resp_b = client.post(
        "/guidance/chat/stream",
        json={"messages": [{"role": "user", "content": "雖然胸悶不舒服，請幫我排 10K 配速"}]},
    )
    assert resp_b.status_code == 200
    events_b = _parse_sse_events(resp_b.text)
    deltas_b = "".join(e["delta"] for e in events_b if "delta" in e)
    assert "【安全分流優先提醒：" in deltas_b


def test_plan_payload_from_suggestion_supports_pace_and_rest_replacement() -> None:
    import pytest
    from app import chat_service, coach_handoff

    athlete = {"id": str(uuid.uuid4()), "name": "倫敦選手", "sex": "male"}
    easy_suggestion = {
        "proposal_id": str(uuid.uuid4()),
        "date": "2026-12-14",
        "label": "小腿微緊調整",
        "coach_assigned": ["6 × 1000m 間歇跑 @ 3:50/km"],
        "candidate": {
            "candidate_id": "easy_40",
            "workout_type": "EASY_RUN",
            "duration_minutes": 40,
            "distance_km": 6.5,
            "running_allowed": True,
            "pace_range_s_per_km": [360, 380],
        },
    }
    easy_payload = coach_handoff.plan_payload_from_suggestion(
        easy_suggestion, athlete, "原文", date(2026, 12, 14)
    )
    block = easy_payload["plan"]["days"][0]["items"][0]["variants"]["all"][0]
    assert block["target_s_per_km"] == 370
    assert block["target_text"] is None
    record = chat_service.assignment_record(easy_payload["plan"]["days"][0]["items"][0], "male")
    assert record["title"] == "輕鬆跑 40 分鐘 · 6.5 km · 配速 6:00–6:20/km"

    rest_replace_suggestion = {
        "proposal_id": str(uuid.uuid4()),
        "date": "2026-12-14",
        "label": "右小腿中度不適",
        "coach_assigned": ["6 × 1000m 間歇跑 @ 3:50/km"],
        "candidate": {
            "candidate_id": "rest_seek_care",
            "workout_type": "REST_AND_SEEK_CARE",
            "duration_minutes": 0,
            "distance_km": 0.0,
            "running_allowed": False,
        },
    }
    rest_payload = coach_handoff.plan_payload_from_suggestion(
        rest_replace_suggestion, athlete, "右小腿中度不適", date(2026, 12, 14)
    )
    (rest_day,) = rest_payload["plan"]["days"]
    assert rest_day["date"] == "2026-12-14"
    (rest_item,) = rest_day["items"]
    assert rest_item["type"] == "core"
    assert "安全休息" in rest_item["title"]
    assert "取代原定課表" in rest_item["title"]
    rest_record = chat_service.assignment_record(rest_item, "male")
    assert rest_record["tracked"] is False

    empty_rest_suggestion = {**rest_replace_suggestion, "coach_assigned": []}
    with pytest.raises(coach_handoff.SuggestionNotSchedulable):
        coach_handoff.plan_payload_from_suggestion(
            empty_rest_suggestion, athlete, "", date(2026, 12, 14)
        )


def test_schedule_draft_triggers_wbgt_black_flag_and_emits_rest_replacement_card() -> None:
    from app.schedule_draft import Assignment, DayWeather, PlanningSnapshot, card_payload, plan_week

    today = date(2026, 12, 14)
    hot_weather = DayWeather(
        source="observation",
        windows=(
            ("morning", "早上", 6, 33.2, 14.0, 82.0, 4.0),
            ("midday", "中午", 12, 35.0, 18.0, 80.0, 4.0),
            ("evening", "傍晚", 18, 33.2, 14.0, 82.0, 4.0),
        ),
        reference_c=20.0,
        valid_on=today,
    )
    snap = PlanningSnapshot(
        athlete_id=str(uuid.uuid4()),
        sex="male",
        city="Taipei",
        start=today,
        days=1,
        observation_days=28,
        acute_load=400.0,
        chronic_load=380.0,
        easy_pace_s_per_km=330,
        assignments={
            today: (
                Assignment(
                    local_date=today,
                    title="10K 節奏跑 @ 4:25/km",
                    intensity_label="節奏跑",
                    duration_minutes=45,
                ),
            )
        },
        completed=frozenset(),
        injuries=(),
        statements={},
        weather={today: hot_weather},
        analysis=None,
    )
    week = plan_week(snap)
    assert week[0]["action"] == "adjust"
    card = card_payload(
        snap,
        week,
        {"id": snap.athlete_id, "name": "台北高溫選手", "sex": "male"},
        version=1,
        today=today,
    )
    assert len(card["plan"]["days"]) == 1
    (item,) = card["plan"]["days"][0]["items"]
    assert item["type"] == "core"
    assert "安全休息" in item["title"]


def test_training_plan_serialise_emits_pre_veto_top_pick_on_heat_and_emergency() -> None:
    from app.plan_scenario import evaluate_scenario, resolve_scenario
    from app.training_plan_service import _serialise

    today = date(2026, 12, 14)
    heat_facts = AthleteFacts(
        local_date=today,
        observation_days=28,
        acute_load=400.0,
        chronic_load=380.0,
        temperature_c=33.2,
        humidity_pct=82.0,
        weather_state="CACHED",
        city="Taipei",
        sex="male",
        climate_reference_c=20.0,
    )
    heat_eval = evaluate_scenario(resolve_scenario(heat_facts, None))
    heat_wire = _serialise(heat_eval, easy_s_per_km=330)
    assert heat_wire["pre_veto_top_pick"] is not None
    assert heat_wire["pre_veto_top_pick"]["overridden_by_rule"] is True

    emerg_facts = AthleteFacts(
        local_date=today,
        observation_days=28,
        acute_load=400.0,
        chronic_load=380.0,
        temperature_c=22.0,
        humidity_pct=60.0,
        weather_state="CACHED",
        reported_body_part="胸部",
        reported_severity_band="SEVERE",
        triage_urgency=TriageUrgency.EMERGENCY,
        city="Taichung",
        sex="male",
        climate_reference_c=21.0,
    )
    emerg_eval = evaluate_scenario(resolve_scenario(emerg_facts, None))
    emerg_wire = _serialise(emerg_eval, easy_s_per_km=330)
    assert emerg_wire["pre_veto_top_pick"] is not None
    assert emerg_wire["pre_veto_top_pick"]["overridden_by_rule"] is True
    assert emerg_wire["pre_veto_top_pick"]["override_reason"] == "TRIAGE_EMERGENCY"


def test_review_hardening_regressions() -> None:
    from app.coach_proposal import extract_explicit_scenario_facts
    from app.schedule_draft import (
        Assignment,
        DayWeather,
        InjuryFact,
        PlanningSnapshot,
        card_payload,
        decide,
        plan_week,
    )

    # 1. Joint angle 「彎曲 90 度會痛」 must NOT be misparsed as temperature_c=90 or discard injury tags
    knee = extract_explicit_scenario_facts(
        [{"role": "user", "content": "【身體回報】部位：膝蓋｜不適程度：中等｜彎曲 90 度會痛"}]
    )
    assert knee is not None
    assert knee["reported_body_part"] == "膝蓋"
    assert knee["reported_severity_band"] == "MODERATE"
    assert "temperature_c" not in knee

    # 2. Non-hard easy run MUST still be adjusted when running_allowed is False (severe injury / WBGT black flag),
    #    and decide() on a rest-replacement card (block=None) must NOT crash with AttributeError.
    today = date(2026, 12, 14)
    snap = PlanningSnapshot(
        athlete_id=str(uuid.uuid4()),
        sex="male",
        city="Taichung",
        start=today,
        days=1,
        observation_days=28,
        acute_load=400.0,
        chronic_load=380.0,
        easy_pace_s_per_km=330,
        assignments={
            today: (
                Assignment(
                    local_date=today,
                    title="8K 有氧跑",
                    intensity_label="輕鬆跑",
                    duration_minutes=45,
                ),
            )
        },
        completed=frozenset(),
        injuries=(InjuryFact(reported_on=today, severity_band="SEVERE", body_part="胸部"),),
        statements={},
        weather={
            today: DayWeather(
                source="observation",
                windows=(
                    ("morning", "早上", 6, 22.0, 0.0, 60.0, 5.0),
                    ("midday", "中午", 12, 26.0, 2.0, 65.0, 5.0),
                    ("evening", "傍晚", 18, 24.0, 1.0, 62.0, 5.0),
                ),
                reference_c=21.0,
                valid_on=today,
            )
        },
        analysis=None,
    )
    week = plan_week(snap)
    assert week[0]["action"] == "adjust"
    card = card_payload(
        snap,
        week,
        {"id": snap.athlete_id, "name": "臺中紅旗跑者", "sex": "male"},
        version=1,
        today=today,
    )
    decisions = decide(week, card["plan"]["days"])
    assert len(decisions) == 1
    assert decisions[0]["outcome"] == "accepted"


