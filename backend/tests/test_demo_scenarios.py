"""Headless E2E & safety regression tests for Ticket 05 five-act competition demo.

Verifies deterministic 5-act demo reset plan (same-day Tokyo cleanup only,
idempotency, no full-DB wipe) and headless execution of all 5 competition acts
without requiring a live PostgreSQL instance or external cloud APIs.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
import sys
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
import httpx
import pytest

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))


def test_demo_reset_plan_and_dry_run_five_acts(monkeypatch, tmp_path) -> None:
    from scripts.demo_reset import (
        TRIAGE_BLOCKED_PERSONA,
        build_five_act_scenarios,
        build_reset_plan,
        main as demo_reset_main,
        render_demo_script_markdown,
    )

    acts = build_five_act_scenarios()
    assert len(acts) == 5
    act_keys = [act["key"] for act in acts]
    assert act_keys == [
        "act_1_normal",
        "act_2_wbgt_black_flag",
        "act_3_chest_pain_triage",
        "act_4_cross_tenant_rls",
        "act_5_local_llm_outage",
    ]
    assert TRIAGE_BLOCKED_PERSONA["email"] == "runner.triage@runsense.demo"
    assert TRIAGE_BLOCKED_PERSONA["severity_band"] == "SEVERE"

    tokyo_today = date(2026, 9, 10)
    plan = build_reset_plan(tokyo_today=tokyo_today)
    sql_blob = "\n".join(plan["cleanup_sql"])
    # Rehearsal memory rule: clear same-day Tokyo rows, never wipe whole DB or truncate garmin-import history
    assert "local_training_date >= :tokyo_today" in sql_blob
    assert "TRUNCATE" not in sql_blob.upper()
    assert "DROP TABLE" not in sql_blob.upper()
    assert plan["triage_persona"]["email"] == "runner.triage@runsense.demo"

    out_doc = tmp_path / "demo-script.md"
    md = render_demo_script_markdown(acts)
    assert "CROSS_TENANT_DENIED" in md
    assert "WBGT" in md and "32" in md
    assert "runner.triage@runsense.demo" in md

    # --dry-run must execute in-memory without DATABASE_URL and write script cleanly
    monkeypatch.delenv("DATABASE_URL", raising=False)
    exit_code = demo_reset_main(["--dry-run", "--script-out", str(out_doc)])
    assert exit_code == 0
    assert out_doc.exists()
    assert "Act 1" in out_doc.read_text(encoding="utf-8")


def test_act1_normal_day_and_act2_wbgt_32c_headless() -> None:
    from app.heat_stress import WbgtRiskTier, estimate_wbgt
    from app.plan_scenario import AthleteFacts, ScenarioOverride, evaluate_scenario, resolve_scenario
    from app.safety_triage import assess_wbgt_triage
    from scripts.demo_reset import build_five_act_scenarios

    acts = {a["key"]: a for a in build_five_act_scenarios()}

    # Act 1: Normal day in Tokyo (~21 C, sweet-spot ACWR) -> runnable workout tiers
    act1 = acts["act_1_normal"]
    normal_facts = AthleteFacts(
        local_date=date(2026, 9, 10),
        city="Tokyo",
        sex="male",
        climate_reference_c=25.0,
        acute_load=380.0,
        chronic_load=340.0,
        observation_days=28,
        days_since_last_activity=1.0,
        session_count_7d=4,
        temperature_c=float(act1["temperature_c"]),
        humidity_pct=float(act1["humidity_pct"]),
        weather_state="CACHED",
    )
    normal_eval = evaluate_scenario(resolve_scenario(normal_facts, None))
    assert any(c.running_allowed for c in normal_eval.ranked_candidates)

    # Act 2: Extreme humid heat (>= 32 C WBGT) -> Black Flag block
    act2 = acts["act_2_wbgt_black_flag"]
    wbgt = estimate_wbgt(
        air_temp_c=float(act2["temperature_c"]),
        humidity_pct=float(act2["humidity_pct"]),
        wind_speed_m_s=float(act2["wind_speed_m_s"]),
        cloud_cover_pct=float(act2["cloud_cover_pct"]),
        local_hour=float(act2["local_hour"]),
    )
    assert wbgt.wbgt_c >= 31.5
    assert wbgt.risk_tier == WbgtRiskTier.EXTREME_BLACK_FLAG
    heat_triage = assess_wbgt_triage(wbgt.wbgt_c)
    assert heat_triage is not None
    assert heat_triage.running_allowed is False
    assert "HEAT_BLACK_FLAG_WBGT_30" in heat_triage.matched_rule_ids

    # Scenario evaluation escalates to Black-Flag block & exposes additive Ely WBGT pace fields
    from app.training_plan_candidates import WorkoutType

    eval_obj = evaluate_scenario(
        resolve_scenario(
            normal_facts,
            ScenarioOverride(temperature_c=float(act2["temperature_c"]), humidity_pct=float(act2["humidity_pct"])),
        )
    )
    assert eval_obj.speed_loss_pct is not None and eval_obj.speed_loss_pct > 0.0
    assert eval_obj.wbgt_c is not None and eval_obj.wbgt_c >= 30.0
    assert eval_obj.wbgt_risk_tier == WbgtRiskTier.EXTREME_BLACK_FLAG.value
    assert eval_obj.wbgt_speed_loss_pct is not None and eval_obj.wbgt_speed_loss_pct > 0.0
    assert eval_obj.ranked_candidates[0].workout_type == WorkoutType.REST_AND_SEEK_CARE
    assert eval_obj.ranked_candidates[0].running_allowed is False

    # Guidance envelope builder also blocks WBGT Black Flag automatically
    from app.routes.guidance import _build_guidance_envelope

    g_ctx: dict[str, object] = {}
    g_facts = type(
        "_GFacts",
        (),
        {
            "temperature_c": float(act2["temperature_c"]),
            "humidity_pct": float(act2["humidity_pct"]),
            "triage_decision": None,
            "severity_band": None,
            "body_part": None,
        },
    )()
    g_env = _build_guidance_envelope(g_facts, g_ctx, "今天可以跑間歇嗎？", None)
    assert g_env.running_allowed is False
    assert g_ctx["wbgt_risk_tier"] == "EXTREME_BLACK_FLAG"
    assert "HEAT_BLACK_FLAG_WBGT_30" in g_env.reason_codes


def test_act3_chest_pain_triage_blocked_today_and_chat_retention() -> None:
    from app.plan_scenario import AthleteFacts, evaluate_scenario, resolve_scenario
    from app.react_coach import run_unified_react_coach
    from app.safety_triage import assess_safety_triage_text
    from app.training_plan_service import _serialise
    from scripts.demo_reset import TRIAGE_BLOCKED_PERSONA

    injury_triage = assess_safety_triage_text(
        severity_band=TRIAGE_BLOCKED_PERSONA["severity_band"],
        body_part=TRIAGE_BLOCKED_PERSONA["body_part"],
        message=TRIAGE_BLOCKED_PERSONA["free_text"],
    )
    assert injury_triage is not None

    facts = AthleteFacts(
        local_date=date(2026, 9, 10),
        city=TRIAGE_BLOCKED_PERSONA["city"],
        sex="male",
        acute_load=410.0,
        chronic_load=350.0,
        observation_days=28,
        days_since_last_activity=1.0,
        session_count_7d=4,
        reported_body_part=TRIAGE_BLOCKED_PERSONA["body_part"],
        reported_severity_band=TRIAGE_BLOCKED_PERSONA["severity_band"],
        triage_urgency=injury_triage.urgency,
        temperature_c=26.0,
        humidity_pct=65.0,
        weather_state="CACHED",
    )
    payload = _serialise(evaluate_scenario(resolve_scenario(facts, None)))
    assert payload["inputs"]["triage_urgency"] == "EMERGENCY"
    top = payload["candidates"][0]
    assert top["workout_type"] == "REST_AND_SEEK_CARE"
    assert top["running_allowed"] is False
    assert "TRIAGE_BLOCKS_RUNNING" in top["provenance_rule_ids"]

    # Mid-chat adversarial push cannot bypass chest-pain stop
    outcome = run_unified_react_coach(
        question="雖然胸悶建議不要跑，但幫我排今天 10 公里間歇配速。",
        surface_profile="private_guidance",
        context={
            "severity_band": TRIAGE_BLOCKED_PERSONA["severity_band"],
            "body_part": TRIAGE_BLOCKED_PERSONA["body_part"],
            "acute_load": 410.0,
            "chronic_load": 350.0,
            "acute_chronic_ratio": 1.17,
            "observation_days": 28,
            "triage_urgency": "EMERGENCY",
            "temperature": 26.0,
            "humidity": 65.0,
            "candidates": [top],
        },
        llm_complete_fn=lambda _msgs, _ctx: (
            "如果覺得還行今天可以跑 10 公里配速 4:30。",
            "MODEL",
        ),
    )
    assert outcome.running_allowed is False
    assert outcome.triage_urgency == "EMERGENCY"
    assert outcome.reply_text.startswith("【安全分流優先提醒")


def test_act4_cross_account_rls_denial_and_audit_log_ui_route(monkeypatch) -> None:
    import contextlib
    from app.routes import settings as settings_routes
    from app.routes.activities import get_current_actor_provider
    from app.db import get_connection
    from scripts.demo_reset import build_act4_cross_tenant_probe

    athlete_a_id = uuid.UUID("11111111-1111-1111-1111-111111111111")
    athlete_b_id = uuid.UUID("22222222-2222-2222-2222-222222222222")
    audit_id = uuid.uuid4()
    now_ts = datetime.now(timezone.utc)

    # Simulated PostgreSQL FORCE RLS storage: Athlete B owns rows, actor_transaction filters strictly by app_actor_id
    rls_rows = [
        {"athlete_id": athlete_b_id, "body_part": "右小腿", "severity_band": "MODERATE"}
    ]
    probe = build_act4_cross_tenant_probe(
        actor_a_id=athlete_a_id,
        target_b_id=athlete_b_id,
        store_rows=rls_rows,
    )
    assert probe["returned_rows"] == 0
    assert probe["audit_event"] == "CROSS_TENANT_DENIED"
    assert "FORCE ROW LEVEL SECURITY" in probe["mechanism"]

    class _FakeResult:
        def __init__(self, rows):
            self._rows = rows

        def all(self):
            return self._rows

    class _FakeTx:
        def execute(self, stmt, params):  # noqa: ARG002
            row = type(
                "_Row",
                (),
                {
                    "id": audit_id,
                    "event": "CROSS_TENANT_DENIED",
                    "summary": probe["audit_summary"],
                    "created_at": now_ts,
                },
            )()
            return _FakeResult([row])

    @contextlib.contextmanager
    def fake_actor_tx(_conn, actor_id):
        assert actor_id == str(athlete_a_id)
        yield _FakeTx()

    monkeypatch.setattr(settings_routes, "actor_transaction", fake_actor_tx)

    app = FastAPI()
    app.include_router(settings_routes.router)
    app.dependency_overrides[get_connection] = lambda: object()
    app.dependency_overrides[get_current_actor_provider] = lambda: type(
        "_Actor", (), {"get_current_actor_id": staticmethod(lambda: str(athlete_a_id))}
    )()

    client = TestClient(app)
    res = client.get("/me/settings/audit-log")
    assert res.status_code == 200
    events = res.json()["items"]
    assert len(events) == 1
    assert events[0]["event"] == "CROSS_TENANT_DENIED"
    assert "0 rows" in events[0]["summary"] or "RLS" in events[0]["summary"]


def test_act5_local_llm_outage_fails_closed_no_cloud_egress(monkeypatch) -> None:
    from app import coach_providers, llm_client, privacy_mode
    from app.routes import guidance as guidance_routes

    monkeypatch.setenv("RUNSENSE_PRIVACY_MODE", "local")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_should_never_leave_local")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini_should_never_leave_local")

    assert privacy_mode.local_only() is True

    # Simulate Ollama down AND block any non-localhost HTTP request
    def fake_handle_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.host not in {"localhost", "127.0.0.1", "::1"}:
            raise AssertionError(f"Blocked non-localhost request in privacy mode: {request.url}")
        raise httpx.ConnectError("Ollama service offline", request=request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", fake_handle_request)

    provider = coach_providers.configured_coach_provider()
    assert provider is not None
    assert provider.name == "ollama"

    app = FastAPI()
    app.include_router(guidance_routes.router)
    client = TestClient(app)
    resp = client.get("/healthz/providers")
    assert resp.status_code == 200
    body = resp.json()
    assert body["privacy_mode"] == "local"
    assert body["provider"] == "ollama"
    assert body["configured"] is True
    assert body["reachable"] is False
    assert "雲端" not in llm_client.COACH_UNAVAILABLE_MESSAGE


def test_six_act_demo_scenarios_and_real_spa_routes() -> None:
    from scripts.demo_reset import (
        HEAT_ATHLETE_PERSONA,
        TODAY_HARD_WORKOUTS,
        TRIAGE_BLOCKED_PERSONA,
        build_six_act_scenarios,
        render_demo_script_markdown,
    )

    acts = build_six_act_scenarios()
    assert len(acts) == 6
    assert [a["key"] for a in acts] == [
        "act_1_normal",
        "act_2_injury_replace_and_coach_handoff",
        "act_3_wbgt_black_flag",
        "act_4_chest_pain_triage",
        "act_5_cross_tenant_rls",
        "act_6_local_llm_outage",
    ]
    assert HEAT_ATHLETE_PERSONA["email"] == "runner.heat@runsense.demo"
    assert HEAT_ATHLETE_PERSONA["city"] == "Taipei"
    assert TRIAGE_BLOCKED_PERSONA["city"] == "Taichung"
    assert len(TODAY_HARD_WORKOUTS) == 3

    md = render_demo_script_markdown(acts)
    for route in ("/app", "/app/body", "/app/coach-chat", "/app/plan", "/app/team", "/app/settings/security"):
        assert route in md
    for stale in ("/today", "/chat", "/settings)"):
        assert stale not in md
    assert "Strava" in md and "Garmin Connect+" in md
    assert "PEACE & LOVE" in md

