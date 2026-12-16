from __future__ import annotations

import json
import uuid
import re
from datetime import timedelta
from app import coach_intent as intent, weather_forecast
from app.training_plan_service import TrainingPlanService
from app.plan_scenario import ScenarioOverride
from app.coach_proposal import (
    CoachProposal,
    ProposalOutcome,
    ProposalResult,
    extract_explicit_scenario_facts,
)
from datetime import date as date_type
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import Connection, text

from app.clock import Clock, SystemClock
from app.db import actor_transaction, get_connection
from app.errors import ProfileTimezoneNotSetError
from app.llm_client import (
    propose_scenario_override,
    provider_status,
    select_tone_variant,
    stream_grounded_coach_answer,
)
from app.coach_consultation import CoachConsultation, ConsultationRequest
from app.athlete_pace import easy_pace, pace_range
from app.coach_handoff import can_send_to_coach, coach_assigned_titles, recent_outcomes, share_proposal
from app.coach_proposal import validated_override
from app.evidence_retriever import EvidenceQuery
from app.coach_proposal_store import (
    accept_proposal,
    dismiss_proposal,
    list_recent,
    record_proposal,
)
from app.plan_scenario import evaluate_scenario, resolve_scenario
from app.coach_consultation_pg import (
    GraphEvidenceReader,
    PostgresConsultationFactsReader,
    PostgresSelfReportReader,
)
from app.providers import CurrentActorProvider, ProfileTimezoneProvider
from app.garmin_ingest import get_latest_wellness
from app.heat_stress import estimate_wbgt
from app.react_coach import AgentSecurityEnvelope, run_unified_react_coach
from app.recommendation_engine import compute_emotional_context, compute_recommendation
from pydantic import BaseModel, Field
from app.routes.activities import get_current_actor_provider, get_profile_timezone_provider
from app.schemas import GuidanceResponse, RecommendationResponse
from app.training_load_store import lock_athlete_training_load, recompute_training_load

router = APIRouter()
_system_clock = SystemClock()


def get_clock() -> Clock:
    return _system_clock


_SELECT_CACHE = text(
    "SELECT recommendation_json, tone_variant_id, computed_at FROM daily_guidance_cache "
    "WHERE athlete_id = :athlete_id AND local_date = :local_date"
)
_INSERT_CACHE = text(
    "INSERT INTO daily_guidance_cache (athlete_id, local_date, recommendation_json, tone_variant_id, computed_at) "
    "VALUES (:athlete_id, :local_date, CAST(:recommendation_json AS jsonb), :tone_variant_id, :computed_at)"
)
_SELECT_TODAYS_LOAD = text(
    "SELECT load_ratio, data_quality, acute_load, chronic_load FROM training_load_daily "
    "WHERE athlete_id = :athlete_id AND date = :local_date AND unit = 'AU'"
)
_PROPOSAL_DAY = text(
    "SELECT local_training_date FROM coach_proposals WHERE id = :id AND athlete_id = :a"
)
_SELECT_TONE_TEXT = text(
    "SELECT text, reviewed_by FROM tone_variant_templates WHERE tone_variant_id = :id"
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)

class CoachChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=30)
    body_part: str | None = None
    severity_band: str | None = None

class CoachChatResponse(BaseModel):
    response: str
    # Whether a model actually produced `response`, or whether the coach could
    # not be reached and this is the standing safe notice. The interface says
    # so explicitly rather than leaving every caller to guess from the text.
    answer_source: Literal["MODEL", "UNAVAILABLE", "NOT_CONFIGURED", "RULES"] = "MODEL"
    rag_citations: list[dict[str, str]] = []
    # A plan worked out from facts the Athlete stated in conversation. Absent
    # whenever they stated none, or whenever the model produced anything that
    # was not a valid statement of facts. It changes nothing until accepted.
    proposal: dict[str, Any] | None = None
    triage_urgency: str | None = None
    running_allowed: bool = True
    agent_trace: list[dict[str, Any]] = []
    media_asset: dict[str, Any] | None = None


def _serialise_proposal(result, tx, athlete_id) -> dict[str, Any] | None:
    """The Athlete-facing shape of a Coach Proposal.

    Carries what changed and what it produced, so the Athlete can judge the
    proposal rather than trust it. Nothing here has been applied.
    """
    if result.proposal is None:
        return None

    evaluation = result.proposal.evaluation
    scenario = evaluation.scenario
    # paces from the Athlete's own easy runs, by rule (app/athlete_pace.py)
    easy = easy_pace(tx, athlete_id, scenario.facts.local_date)
    effective_speed_loss = (
        evaluation.wbgt_speed_loss_pct
        if evaluation.wbgt_speed_loss_pct is not None
        else evaluation.speed_loss_pct
    )
    paces = {
        c.candidate_id: pace_range(c.workout_type.value, easy and easy["s_per_km"], effective_speed_loss)
        if c.running_allowed else None
        for c in evaluation.ranked_candidates
    }
    # Recorded so the Athlete can act on it and later see what was proposed.
    proposal_id = record_proposal(tx, athlete_id, evaluation, paces)
    # A day the coach scheduled is the coach's: the Athlete may send this
    # suggestion to the coach, but not apply it themselves (ADR 0003).
    coach_assigned = coach_assigned_titles(tx, athlete_id, scenario.facts.local_date)
    return {
        "id": str(proposal_id),
        "label": scenario.label,
        "changed_facts": list(scenario.overridden_fields),
        "accepted": result.proposal.accepted,
        "abstained": evaluation.abstained,
        "confidence": evaluation.confidence,
        "reason_code": evaluation.reason_code,
        "speed_loss_pct": evaluation.speed_loss_pct,
        "wbgt_c": evaluation.wbgt_c,
        "wbgt_risk_tier": evaluation.wbgt_risk_tier,
        "wbgt_speed_loss_pct": evaluation.wbgt_speed_loss_pct,
        "pacing_is_extrapolated": evaluation.pacing_is_extrapolated,
        "facts": {
            "local_date": scenario.facts.local_date.isoformat(),
            "temperature_c": scenario.facts.temperature_c,
            "humidity_pct": scenario.facts.humidity_pct,
            "available_minutes": scenario.facts.available_minutes,
            "reported_body_part": scenario.facts.reported_body_part,
            "reported_severity_band": scenario.facts.reported_severity_band,
        },
        "coach_assigned": coach_assigned,
        "self_apply_allowed": not coach_assigned,
        # 「傳給教練」 is only offered to someone who has a coach to send to
        "can_send_to_coach": can_send_to_coach(tx, athlete_id),
        "easy_pace": easy,
        "candidates": [
            {
                "candidate_id": candidate.candidate_id,
                "workout_type": candidate.workout_type.value,
                "duration_minutes": candidate.duration_minutes,
                "distance_km": candidate.distance_km,
                "running_allowed": candidate.running_allowed,
                "pace_range_s_per_km": paces[candidate.candidate_id],
            }
            for candidate in evaluation.ranked_candidates
        ],
    }


def _coach_context(facts, coach_assigned: list[str], suggestion_outcomes: list[str]) -> dict[str, Any]:
    """Build the provider context once, including fixed Safety Triage and
    what the coach has scheduled today (which the AI may not change)."""
    triage = facts.triage_decision
    recent_training = facts.recent_training
    return {
        "observation_days": facts.observation_days,
        "coach_assigned": coach_assigned,
        # what the real coach did with this coach's earlier suggestions (ADR 0003)
        "suggestion_outcomes": suggestion_outcomes,
        "city": facts.city,
        "temperature": facts.temperature_c,
        "humidity": facts.humidity_pct,
        "acute_load": facts.acute_load,
        "chronic_load": facts.chronic_load,
        "load_ratio": facts.load_ratio,
        "body_part": facts.body_part,
        "severity_band": facts.severity_band,
        "has_injury_issue": facts.has_self_reported_issue,
        "triage_urgency": triage.urgency.value if triage else None,
        "triage_rule_version": triage.rule_version if triage else None,
        "triage_matched_rules": list(triage.matched_rule_ids) if triage else [],
        "triage_running_allowed": triage.running_allowed if triage else None,
        "triage_next_step": triage.immediate_next_step if triage else None,
        "recent_training": (
            {
                "window_days": recent_training.window_days,
                "activity_count": recent_training.activity_count,
                "total_distance_km": recent_training.total_distance_km,
                "total_duration_minutes": recent_training.total_duration_minutes,
                "average_heart_rate_bpm": recent_training.average_heart_rate_bpm,
                "average_cadence_spm": recent_training.average_cadence_spm,
                "recent_activities": [
                    {
                        "local_training_date": str(activity.local_training_date),
                        "distance_km": activity.distance_km,
                        "duration_minutes": activity.duration_minutes,
                        "average_heart_rate_bpm": activity.average_heart_rate_bpm,
                        "average_cadence_spm": activity.average_cadence_spm,
                        "rpe": activity.rpe,
                    }
                    for activity in recent_training.recent_activities
                ],
            }
            if recent_training is not None
            else None
        ),
        "rag_passages": [
            {
                "title": passage.title,
                "publisher": passage.publisher,
                "text": passage.text,
                "source_url": passage.source_url,
            }
            for passage in facts.evidence
        ],
    }


def _build_guidance_envelope(
    facts,
    context: dict[str, Any],
    last_user_msg: str,
    injury_free_text: str | None,
) -> AgentSecurityEnvelope:
    """Attach computed WBGT into context and build monotonic safety envelope."""
    wbgt_c: float | None = None
    if facts.temperature_c is not None and facts.humidity_pct is not None:
        wbgt = estimate_wbgt(float(facts.temperature_c), float(facts.humidity_pct))
        wbgt_c = wbgt.wbgt_c
        context["wbgt_c"] = wbgt.wbgt_c
        context["wbgt_risk_tier"] = wbgt.risk_tier.value
    return AgentSecurityEnvelope.from_inputs(
        message=last_user_msg,
        recorded_urgency=facts.triage_decision.urgency if facts.triage_decision else None,
        severity_band=facts.severity_band,
        body_part=facts.body_part,
        free_text=injury_free_text,
        wbgt_c=wbgt_c,
    )


def _latest_injury_free_text(tx: Connection, athlete_id: uuid.UUID, local_date: date_type) -> str | None:
    try:
        with tx.begin_nested():
            row = tx.execute(
                text(
                    "SELECT r.has_issue, d.free_text "
                    "FROM injury_reports r "
                    "LEFT JOIN injury_report_details d ON d.injury_report_id = r.id "
                    "WHERE r.athlete_id = :a "
                    "AND r.local_training_date BETWEEN :lo AND :hi "
                    "ORDER BY r.local_training_date DESC, r.reported_at DESC LIMIT 1"
                ),
                {
                    "a": athlete_id,
                    "lo": local_date.fromordinal(local_date.toordinal() - 6),
                    "hi": local_date,
                },
            ).first()
            if row is not None and bool(row.has_issue) and row.free_text:
                return str(row.free_text)
    except Exception:
        return None
    return None


def _latest_fit_analysis(tx: Connection, athlete_id: uuid.UUID) -> dict[str, Any] | None:
    try:
        with tx.begin_nested():
            row = tx.execute(
                text(
                    "SELECT w.signature, w.metrics "
                    "FROM workout_analyses w "
                    "JOIN completed_activities a ON a.id = w.activity_id "
                    "WHERE w.athlete_id = :a AND a.deleted_at IS NULL "
                    "ORDER BY a.local_training_date DESC, w.updated_at DESC LIMIT 1"
                ),
                {"a": athlete_id},
            ).first()
            if row is not None:
                return {"signature": row.signature, "metrics": dict(row.metrics or {})}
    except Exception:
        return None
    return None


@router.post("/guidance/chat", response_model=CoachChatResponse)
def chat_with_coach(
    req: CoachChatRequest,
    conn: Connection = Depends(get_connection),
    actor_provider: CurrentActorProvider = Depends(get_current_actor_provider),
    timezone_provider: ProfileTimezoneProvider = Depends(get_profile_timezone_provider),
    clock: Clock = Depends(get_clock),
) -> CoachChatResponse:
    return _answer(req, conn, actor_provider, timezone_provider, clock)[0]


def _answer(req, conn, actor_provider, timezone_provider, clock):
    actor_id_raw = actor_provider.get_current_actor_id()
    actor_id = uuid.UUID(actor_id_raw)
    msg_dicts = [{"role": m.role, "content": m.content} for m in req.messages]
    question = next((m["content"] for m in reversed(msg_dicts) if m["role"] == "user"), "")
    if intent.private_request(question):
        guard = AgentSecurityEnvelope.from_inputs(message=question)
        return CoachChatResponse(response=guard.enforce_on_reply("不能查詢他人的私人訓練資料。"),
                                 running_allowed=guard.running_allowed, triage_urgency=guard.triage_urgency,
                                 answer_source="RULES"), []
    with actor_transaction(conn, actor_id_raw) as tx:
        timezone_name = timezone_provider.get_profile_timezone(str(actor_id)) or "Asia/Taipei"
        try:
            today = clock.now_utc().astimezone(ZoneInfo(timezone_name)).date()
        except Exception:
            today = clock.now_utc().date()

        facts = CoachConsultation(
            facts_reader=PostgresConsultationFactsReader(tx, today),
            self_report_reader=PostgresSelfReportReader(tx),
            evidence_reader=GraphEvidenceReader(tx),
        ).assemble(
            ConsultationRequest(
                actor_id=str(actor_id),
                messages=msg_dicts,
                body_part=intent.area(question) or req.body_part,
                severity_band=req.severity_band,
            )
        )
        coach_assigned = coach_assigned_titles(tx, actor_id, facts.local_date)
        outcomes = recent_outcomes(tx, actor_id)
        wellness = get_latest_wellness(tx, actor_id, on_date=facts.local_date)
        injury_free_text = _latest_injury_free_text(tx, actor_id, facts.local_date)
        latest_fit_analysis = _latest_fit_analysis(tx, actor_id)

        context = _coach_context(facts, coach_assigned, outcomes)
        envelope = _build_guidance_envelope(facts, context, question, injury_free_text)
        if not envelope.running_allowed:
            # A stopped athlete may ask their coach to replace today's session.
            # Preserve the immediate warning and never generate a running option.
            replacement = None
            if (coach_assigned and envelope.triage_urgency != "EMERGENCY"
                    and re.search(r"今天|今日|today", question, re.I)
                    and re.search(r"課表|替換|調課|plan|workout", question, re.I)
                    and not re.search(r"明天|後天|tomorrow", question, re.I)):
                planning, accepted = TrainingPlanService(conn, clock).consultation_inputs(tx, actor_id, today)
                stopped = evaluate_scenario(resolve_scenario(planning, accepted))
                if stopped.ranked_candidates and all(not c.running_allowed for c in stopped.ranked_candidates):
                    replacement = _serialise_proposal(
                        ProposalResult(CoachProposal(stopped), ProposalOutcome.PROPOSED), tx, actor_id)
            return CoachChatResponse(response=envelope.stop_running_banner(), running_allowed=False,
                                     proposal=replacement, triage_urgency=envelope.triage_urgency,
                                     answer_source="RULES"), []
        planning, accepted = TrainingPlanService(conn, clock).consultation_inputs(tx, actor_id, today)

    budget = intent.minutes(question)
    pain = intent.discomfort(question) and not intent.education(question)
    rain = intent.rain_question(question)
    wants_plan = budget is not None or pain or re.search(
        r"課表|今天練|跑什麼|怎麼跑|怎麼練|練什麼|安排|能跑|可以跑|強度|plan|workout|should I run", question, re.I)
    prior = [m["content"] for m in msg_dicts if m["role"] == "user"][:-1]
    if wants_plan and budget is None:
        budget = next((n for q in reversed(prior) if re.search("今天|只有|剩下|today|only", q, re.I)
                       and (n := intent.minutes(q)) is not None), None)
    if budget is not None and not 1 <= budget <= 600:
        return CoachChatResponse(
            response="請輸入 1 至 600 分鐘的可用時間。",
            running_allowed=envelope.running_allowed,
            triage_urgency=envelope.triage_urgency,
            answer_source="RULES",
        ), []
    if wants_plan and re.search("明天|tomorrow|後天", question, re.I) and not rain:
        return CoachChatResponse(
            response="請到課表試算選擇日期，今天的安排尚未變更。",
            running_allowed=envelope.running_allowed,
            triage_urgency=envelope.triage_urgency,
            answer_source="RULES",
        ), []
    explicit_facts = extract_explicit_scenario_facts(
        msg_dicts, body_part=req.body_part, severity_band=req.severity_band
    ) or {}
    if intent.education(question) or rain:
        explicit_facts = {}
    if not wants_plan:
        for field in ("reported_body_part", "reported_severity_band", "available_minutes"):
            explicit_facts.pop(field, None)
    if wants_plan:
        for previous in prior:
            if intent.education(previous):
                continue
            guard = AgentSecurityEnvelope.from_inputs(message=previous, severity_band=intent.severity(previous))
            envelope = envelope.escalate(guard.triage_urgency)
            if intent.severity(previous) and not pain:
                explicit_facts["reported_severity_band"] = intent.severity(previous)
                explicit_facts["reported_body_part"] = intent.area(previous)
    if intent.severity(question) == "SEVERE":
        explicit_facts["reported_severity_band"] = "SEVERE"
    change = ScenarioOverride(
        available_minutes=budget if budget is not None else explicit_facts.get("available_minutes"),
        temperature_c=explicit_facts.get("temperature_c"),
        humidity_pct=explicit_facts.get("humidity_pct"),
        reported_body_part=(
            (intent.area(question) if pain else None) or explicit_facts.get("reported_body_part")
        ),
        reported_severity_band=(
            explicit_facts.get("reported_severity_band")
            or intent.severity(question)
        ),
    )
    factual = wants_plan or rain or re.search(
        r"睡|HRV|FIT|步頻|心率|漂移|天氣|熱|氣溫|配速|負荷|指引|文獻|load|sleep|cadence|pace|weather|heat|guidance|evidence", question, re.I)
    if not factual and change.is_empty():
        try:
            inferred = validated_override(propose_scenario_override(msg_dicts, {"local_date": str(today)}))
        except Exception:
            inferred = None
        if inferred and inferred.local_date in (None, today):
            change = inferred
    if not change.is_empty():
        wants_plan = factual = True
    if accepted:
        envelope = envelope.escalate(resolve_scenario(planning, accepted).triage_urgency)
    effective = accepted.merged_with(change) if accepted else change
    evaluation = evaluate_scenario(resolve_scenario(planning, effective))
    heat_reason = (
        "HEAT_BLACK_FLAG_WBGT_30"
        if evaluation.wbgt_risk_tier == "EXTREME_BLACK_FLAG"
        else None
    )
    envelope = envelope.escalate(evaluation.scenario.triage_urgency, heat_reason)
    if not envelope.running_allowed:
        return CoachChatResponse(response=envelope.stop_running_banner(), running_allowed=False,
                                 triage_urgency=envelope.triage_urgency, answer_source="RULES"), []
    context.update(wbgt_c=evaluation.wbgt_c, temperature=evaluation.scenario.facts.temperature_c,
                   humidity=evaluation.scenario.facts.humidity_pct,
                   wellness=wellness.to_dict() if wellness else None, latest_fit_analysis=latest_fit_analysis,
                   climate_reference_c=planning.climate_reference_c, sex=planning.sex,
                   plan_evaluation={"abstained": evaluation.abstained, "candidates": [
                       {"workout_type": c.workout_type.value, "duration_minutes": c.duration_minutes,
                        "running_allowed": c.running_allowed} for c in evaluation.ranked_candidates]})
    proposal = None
    if wants_plan and not change.is_empty() and not rain:
        with actor_transaction(conn, actor_id_raw) as tx:
            proposal = _serialise_proposal(ProposalResult(CoachProposal(evaluation), ProposalOutcome.PROPOSED), tx, actor_id)

    def complete(msgs, enriched):
        answer = "".join(stream_grounded_coach_answer(msgs, enriched))
        return answer, "MODEL" if answer else "UNAVAILABLE"

    outcome = run_unified_react_coach(
        question=question, envelope=envelope, context=context, messages=msg_dicts,
        athlete_id=actor_id, local_date=facts.local_date, llm_complete_fn=None if factual else complete)
    if factual:
        parts = []
        if rain:
            day = today + timedelta(days=int(bool(re.search("明天|tomorrow", question, re.I))))
            parts.append(weather_forecast.rain_summary(facts.city, day))
        for item in outcome.trace:
            if item.action == "observe_athlete_status" and not re.search("負荷|load|acwr", question, re.I):
                continue
            if item.action == "evaluate_training_plan":
                continue
            if item.action == "compute_heat_pace" and rain and not re.search("熱|配速|氣溫", question):
                continue
            if item.action == "retrieve_evidence":
                continue
            parts.append(item.observation)
        if wants_plan and not rain:
            parts.insert(0, intent.describe_plan(context, question))
            if proposal:
                parts.append("這是試算，尚未更動課表。")
        if pain or intent.education(question) or re.search("文獻|指引|evidence", question, re.I):
            focus, stage = intent.area(question), intent.phase(question)
            passages = [p for p in facts.evidence
                        if (not focus or focus in getattr(p, "body_parts", ()))
                        and (not stage or stage == getattr(p, "phase", None))]
            if passages:
                cited = next((p for p in passages if getattr(p, "phase", None) == (stage or "PROTECTION")), passages[0])
                parts.append(f"《{cited.title}》{cited.text}（{cited.publisher}）")
                context["rag_passages"].sort(key=lambda p: p["title"] != cited.title)
            else:
                parts.append("目前沒有符合部位的指引，可在健康指引查看其他階段。")
        response_text = "\n\n".join(parts) or "目前缺少對應資料，請補充想查看的紀錄。"
        if not outcome.running_allowed:
            response_text = outcome.reply_text
        else:
            response_text = envelope.enforce_on_reply(response_text)
    else:
        response_text = outcome.reply_text
    steps = [
        {
            "step": "READ_TRAINING_LOAD",
            "observation_days": facts.observation_days,
            "load_ratio": facts.load_ratio,
            "activity_count": (
                facts.recent_training.activity_count if facts.recent_training else 0
            ),
            "recent_activity_count": (
                len(facts.recent_training.recent_activities)
                if facts.recent_training
                else 0
            ),
            "total_distance_km": (
                facts.recent_training.total_distance_km
                if facts.recent_training
                else 0.0
            ),
        },
        {
            "step": "REVIEWED_GUIDANCE",
            "count": len(facts.evidence),
            # What was actually consulted, so the Athlete can open it.
            "citations": [
                {
                    "evidence_id": passage.evidence_id,
                    "title": passage.title,
                    "publisher": passage.publisher,
                    "source_url": passage.source_url,
                    "body_parts": list(getattr(passage, "body_parts", ()) or ()),
                    "phase": getattr(passage, "phase", None),
                }
                for passage in facts.evidence
            ],
        },
        {
            "step": "CONSIDERED_OPTIONS",
            "count": len(evaluation.ranked_candidates),
            "personalised": not evaluation.abstained,
        },
    ]


    return CoachChatResponse(
        response=response_text, answer_source="RULES" if factual else outcome.answer_source,
        rag_citations=context["rag_passages"][:3], proposal=proposal,
        triage_urgency=outcome.triage_urgency, running_allowed=outcome.running_allowed,
        agent_trace=[{"step": t.step, "action": t.action, "observation": t.observation} for t in outcome.trace],
        media_asset=outcome.media_asset), steps


@router.post("/guidance/chat/stream")
def stream_chat_with_coach(
    req: CoachChatRequest,
    conn: Connection = Depends(get_connection),
    actor_provider: CurrentActorProvider = Depends(get_current_actor_provider),
    timezone_provider: ProfileTimezoneProvider = Depends(get_profile_timezone_provider),
    clock: Clock = Depends(get_clock),
):
    answer, steps = _answer(req, conn, actor_provider, timezone_provider, clock)

    def events():
        for step in steps:
            yield f"data: {json.dumps(step, ensure_ascii=False)}\n\n"
        for start in range(0, len(answer.response), 64):
            yield "data: " + json.dumps({"delta": answer.response[start:start+64]}, ensure_ascii=False) + "\n\n"
        if answer.proposal:
            yield "data: " + json.dumps({"proposal": answer.proposal}, ensure_ascii=False) + "\n\n"
        if answer.agent_trace:
            yield "data: " + json.dumps({"agent_trace": answer.agent_trace}, ensure_ascii=False) + "\n\n"
        if answer.media_asset:
            yield "data: " + json.dumps({"media_asset": answer.media_asset}, ensure_ascii=False) + "\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@router.get("/guidance/today", response_model=GuidanceResponse)
def get_todays_guidance(
    llm_tone_enabled: bool = True,
    conn: Connection = Depends(get_connection),
    actor_provider: CurrentActorProvider = Depends(get_current_actor_provider),
    timezone_provider: ProfileTimezoneProvider = Depends(get_profile_timezone_provider),
    clock: Clock = Depends(get_clock),
) -> GuidanceResponse:
    actor_id_raw = actor_provider.get_current_actor_id()
    with actor_transaction(conn, actor_id_raw) as tx:
        actor_id = uuid.UUID(actor_id_raw)

        timezone_name = timezone_provider.get_profile_timezone(str(actor_id))
        if not timezone_name:
            raise ProfileTimezoneNotSetError()
        try:
            today = clock.now_utc().astimezone(ZoneInfo(timezone_name)).date()
        except ZoneInfoNotFoundError as exc:
            raise ProfileTimezoneNotSetError() from exc

        cached = tx.execute(
            _SELECT_CACHE, {"athlete_id": actor_id, "local_date": today}
        ).first()
        if cached is not None:
            return _response_from_cache(today, cached, tx)

        return _compute_and_cache(tx, actor_id, today, llm_tone_enabled)


def _compute_and_cache(
    tx: Connection, actor_id: uuid.UUID, today: date_type, llm_tone_enabled: bool
) -> GuidanceResponse:
    lock_athlete_training_load(tx, actor_id)
    recompute_training_load(tx, actor_id, today)

    load_row = tx.execute(
        _SELECT_TODAYS_LOAD, {"athlete_id": actor_id, "local_date": today}
    ).first()
    load_ratio = float(load_row.load_ratio) if load_row and load_row.load_ratio is not None else None
    data_quality = load_row.data_quality if load_row else "INSUFFICIENT"
    acute_load = float(load_row.acute_load) if load_row else 0.0
    chronic_load = float(load_row.chronic_load) if load_row else 0.0

    recommendation = compute_recommendation(load_ratio, data_quality)

    if llm_tone_enabled:
        emotional_context = compute_emotional_context(
            recommendation.adjustment_reason_code, acute_load, chronic_load
        )
        tone_variant_id = select_tone_variant(
            emotional_context.adjustment_reason_code, emotional_context.load_trend_direction
        )
    else:
        tone_variant_id = "NEUTRAL_FALLBACK"

    recommendation_dict = {
        "workout_type": recommendation.workout_type,
        "duration_minutes": recommendation.duration_minutes,
        "distance_km": recommendation.distance_km,
        "target_pace_sec_per_km": recommendation.target_pace_sec_per_km,
        "intensity_label": recommendation.intensity_label,
        "adjustment_reason_code": recommendation.adjustment_reason_code,
        "algorithm_version": recommendation.algorithm_version,
        "segments": list(recommendation.segments),
    }
    computed_at = tx.execute(text("SELECT now()")).scalar_one()

    tx.execute(
        _INSERT_CACHE,
        {
            "athlete_id": actor_id,
            "local_date": today,
            "recommendation_json": json.dumps(recommendation_dict),
            "tone_variant_id": tone_variant_id,
            "computed_at": computed_at,
        },
    )

    tone_row = tx.execute(_SELECT_TONE_TEXT, {"id": tone_variant_id}).one()
    return GuidanceResponse(
        local_date=today,
        recommendation=RecommendationResponse(**recommendation_dict),
        tone_variant_id=tone_variant_id,
        tone_text=tone_row.text,
        tone_reviewed_by=tone_row.reviewed_by,
        computed_at=computed_at,
    )


def _response_from_cache(today: date_type, cached: Any, tx: Connection) -> GuidanceResponse:
    recommendation_dict = (
        cached.recommendation_json
        if isinstance(cached.recommendation_json, dict)
        else json.loads(cached.recommendation_json)
    )
    if "segments" not in recommendation_dict:
        recommendation_dict["segments"] = list(
            compute_recommendation(None, "INSUFFICIENT").segments
        )
    tone_row = tx.execute(_SELECT_TONE_TEXT, {"id": cached.tone_variant_id}).one()
    return GuidanceResponse(
        local_date=today,
        recommendation=RecommendationResponse(**recommendation_dict),
        tone_variant_id=cached.tone_variant_id,
        tone_text=tone_row.text,
        tone_reviewed_by=tone_row.reviewed_by,
        computed_at=cached.computed_at,
    )


class ProposalOutcomeResponse(BaseModel):
    applied: bool
    # Why nothing was applied, when the Athlete could not have known:
    # COACH_SCHEDULED -- that day is the coach's; send it to the coach.
    reason: str | None = None


class ShareProposalResponse(BaseModel):
    room_ids: list[str]


@router.post("/guidance/proposals/{proposal_id}/accept", response_model=ProposalOutcomeResponse)
def accept_coach_proposal(
    proposal_id: uuid.UUID,
    conn: Connection = Depends(get_connection),
    actor_provider: CurrentActorProvider = Depends(get_current_actor_provider),
) -> ProposalOutcomeResponse:
    """Accept a Coach Proposal, so that day is worked out from its facts --
    unless the coach has scheduled that day (ADR 0003)."""
    actor_id_raw = actor_provider.get_current_actor_id()
    athlete_id = uuid.UUID(actor_id_raw)
    with actor_transaction(conn, actor_id_raw) as tx:
        day = tx.execute(_PROPOSAL_DAY, {"id": proposal_id, "a": athlete_id}).scalar_one_or_none()
        if day is not None and coach_assigned_titles(tx, athlete_id, day):
            return ProposalOutcomeResponse(applied=False, reason="COACH_SCHEDULED")
        applied = accept_proposal(tx, athlete_id, proposal_id)
    return ProposalOutcomeResponse(applied=applied)


@router.post("/guidance/proposals/{proposal_id}/share", response_model=ShareProposalResponse)
def share_coach_proposal(
    proposal_id: uuid.UUID,
    conn: Connection = Depends(get_connection),
    actor_provider: CurrentActorProvider = Depends(get_current_actor_provider),
) -> ShareProposalResponse:
    """Send a Coach Proposal to the Athlete's coach as a Coach Suggestion.
    Nothing is scheduled: the coach decides, in the team chat."""
    actor_id_raw = actor_provider.get_current_actor_id()
    with actor_transaction(conn, actor_id_raw) as tx:
        rooms = share_proposal(tx, uuid.UUID(actor_id_raw), proposal_id)
    if rooms is None:
        raise HTTPException(status_code=404, detail={"error": "PROPOSAL_NOT_FOUND"})
    if not rooms:
        raise HTTPException(status_code=409, detail={"error": "NO_COACH",
                                                     "message": "你目前不是任何隊伍的選手，沒有教練可以傳送。"})
    return ShareProposalResponse(room_ids=rooms)


@router.post("/guidance/proposals/{proposal_id}/dismiss", response_model=ProposalOutcomeResponse)
def dismiss_coach_proposal(
    proposal_id: uuid.UUID,
    conn: Connection = Depends(get_connection),
    actor_provider: CurrentActorProvider = Depends(get_current_actor_provider),
) -> ProposalOutcomeResponse:
    """Decline a Coach Proposal. Nothing about the Athlete's day changes."""
    actor_id_raw = actor_provider.get_current_actor_id()
    with actor_transaction(conn, actor_id_raw) as tx:
        dismiss_proposal(tx, uuid.UUID(actor_id_raw), proposal_id)
    return ProposalOutcomeResponse(applied=False)


@router.get("/guidance/proposals")
def list_coach_proposals(
    conn: Connection = Depends(get_connection),
    actor_provider: CurrentActorProvider = Depends(get_current_actor_provider),
) -> dict[str, Any]:
    """How this Athlete's plan has been adapting, and what they chose."""
    actor_id_raw = actor_provider.get_current_actor_id()
    with actor_transaction(conn, actor_id_raw) as tx:
        return {"proposals": list_recent(tx, uuid.UUID(actor_id_raw))}


@router.get("/guidance/library")
def browse_guidance_library(
    body_part: str | None = None,
    phase: str | None = None,
    topic: str | None = None,
    limit: int = 40,
    conn: Connection = Depends(get_connection),
    actor_provider: CurrentActorProvider = Depends(get_current_actor_provider),
) -> dict[str, Any]:
    """The reviewed guidance behind what the coach says.

    Browsable without having reported anything: an Athlete may want to read
    about a body area before it becomes a problem.
    """
    actor_id_raw = actor_provider.get_current_actor_id()
    with actor_transaction(conn, actor_id_raw) as tx:
        passages = GraphEvidenceReader(tx).retrieve(
            EvidenceQuery(body_part=body_part, phase=phase, topic=topic),
            limit=40,
        )

    # Browsing a stage is exact. Related clinical warnings remain in triage
    # and consultation retrieval, not as false matches in a filtered list.
    passages = [p for p in passages
                if (not body_part or body_part in getattr(p, "body_parts", ()))
                and (not phase or phase == getattr(p, "phase", None))][:max(1, min(limit, 40))]
    return {
        "passages": [
            {
                "evidence_id": passage.evidence_id,
                "title": passage.title,
                "publisher": passage.publisher,
                "source_url": passage.source_url,
                "text": passage.text,
                "phase": getattr(passage, "phase", None),
                "phase_purpose": getattr(passage, "phase_purpose", None),
                "progression_criterion": getattr(passage, "progression_criterion", None),
                "body_parts": list(getattr(passage, "body_parts", ()) or ()),
            }
            for passage in passages
        ]
    }


class ProviderHealthResponse(BaseModel):
    """Whether this process can reach the coach provider right now."""

    configured: bool
    reachable: bool
    provider: str | None = None
    model: str | None = None
    detail: str | None = None
    privacy_mode: Literal["local", "cloud"] = "cloud"


@router.get("/healthz/providers", response_model=ProviderHealthResponse)
def get_provider_health() -> ProviderHealthResponse:
    """Answer 'is the coach reachable from here?' in one request.

    Unauthenticated on purpose: it reports only reachability and never a
    credential, and an operator needs it precisely when nothing else works.
    """
    status = provider_status()
    return ProviderHealthResponse(
        configured=status.configured,
        reachable=status.reachable,
        provider=status.provider,
        model=status.model,
        detail=status.detail,
        privacy_mode=status.privacy_mode,
    )
