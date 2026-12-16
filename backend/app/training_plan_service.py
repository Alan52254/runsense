"""Actor-scoped assembly of auditable daily training-plan candidates."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import Connection, text

from app.athlete_pace import candidate_pace, easy_pace
from app.clock import Clock, SystemClock
from app.db import actor_transaction
from app.coach_proposal_store import accepted_override_for
from app.errors import ProfileTimezoneNotSetError
from app.garmin_ingest import get_latest_wellness
from app.safety_triage import assess_safety_triage_text
from app.plan_scenario import (
    AthleteFacts,
    ScenarioOverride,
    ScenarioEvaluation,
    evaluate_scenario,
    resolve_scenario,
    urgency_from_severity_band,
)

# Same windows the Weather endpoint uses (routes/weather.py): a cache row is
# fresh for 10 minutes, usable-but-stale for 3 hours, and unusable after that.
_CACHED_WINDOW = timedelta(minutes=10)
_STALE_WINDOW = timedelta(hours=3)


def _weather_from_cache(fetched_at: datetime | None, now: datetime | None = None) -> str:
    if fetched_at is None:
        return "UNAVAILABLE"
    current = now if now is not None else datetime.now(UTC)
    at = fetched_at if fetched_at.tzinfo is not None else fetched_at.replace(tzinfo=UTC)
    age = current - at
    if age < _CACHED_WINDOW:
        return "CACHED"
    if age < _STALE_WINDOW:
        return "STALE"
    return "UNAVAILABLE"


class TrainingPlanService:
    def __init__(self, conn: Connection, clock: Clock | None = None):
        self._conn = conn
        self._clock = clock or SystemClock()

    def get_today(self, actor_id: uuid.UUID) -> dict[str, object]:
        """Today is the Plan Scenario with nothing overridden."""
        return self.evaluate(actor_id, None)

    def evaluate(
        self, actor_id: uuid.UUID, override: ScenarioOverride | None
    ) -> dict[str, object]:
        with actor_transaction(self._conn, str(actor_id)) as tx:
            facts = self._read_athlete_facts(tx, actor_id, override)

            # A proposal the Athlete accepted established facts for that day.
            # It is composed with anything the caller states now and resolved
            # ONCE against the Athlete's recorded facts -- resolving twice
            # would hide the recorded severity band behind the accepted
            # override and let an accepted proposal lower urgency (ADR 0001).
            accepted = accepted_override_for(tx, actor_id, facts.local_date)
            effective = (
                accepted.merged_with(override) if accepted is not None else override
            )

            easy = easy_pace(tx, actor_id, facts.local_date)
            return _serialise(
                evaluate_scenario(resolve_scenario(facts, effective)),
                easy_s_per_km=easy["s_per_km"] if easy else None,
            )

    def consultation_inputs(self, tx, actor_id, day):
        """Use the same readings and accepted facts as the Today endpoint."""
        return (self._read_athlete_facts(tx, actor_id, ScenarioOverride(local_date=day)),
                accepted_override_for(tx, actor_id, day))

    def _read_athlete_facts(
        self, tx: Connection, actor_id: uuid.UUID, override: ScenarioOverride | None
    ) -> AthleteFacts:
        profile = tx.execute(
            text("SELECT timezone, city, sex FROM athlete_profiles WHERE user_id = :actor_id"),
            {"actor_id": actor_id},
        ).first()
        if profile is None or not profile.timezone:
            raise ProfileTimezoneNotSetError()
        now_utc = self._clock.now_utc()
        try:
            local_date = now_utc.astimezone(ZoneInfo(profile.timezone)).date()
        except ZoneInfoNotFoundError as exc:
            raise ProfileTimezoneNotSetError() from exc

        # Facts are read for the day the Athlete is asking about.
        if override is not None and override.local_date is not None:
            local_date = override.local_date

        load = tx.execute(
            text(
                "SELECT acute_load, chronic_load, observation_days "
                "FROM training_load_daily WHERE athlete_id = :actor_id AND unit = 'AU' "
                "AND date <= :local_date ORDER BY date DESC LIMIT 1"
            ),
            {"actor_id": actor_id, "local_date": local_date},
        ).first()
        weather = (
            tx.execute(
                text(
                    "SELECT temperature_c, humidity_pct, fetched_at FROM weather_cache "
                    "WHERE city = :city ORDER BY fetched_at DESC LIMIT 1"
                ),
                {"city": profile.city},
            ).first()
            if profile.city
            else None
        )
        injury = tx.execute(
            text(
                "SELECT r.has_issue, r.severity_band, r.body_part, d.free_text "
                "FROM injury_reports r "
                "LEFT JOIN injury_report_details d ON d.injury_report_id = r.id "
                "WHERE r.athlete_id = :actor_id "
                "AND r.local_training_date BETWEEN :inj_start AND :local_date "
                "ORDER BY r.local_training_date DESC, r.reported_at DESC LIMIT 1"
            ),
            {
                "actor_id": actor_id,
                "inj_start": local_date - timedelta(days=6),
                "local_date": local_date,
            },
        ).first()
        active_injury = injury if (injury is not None and bool(injury.has_issue)) else None
        injury_triage = (
            assess_safety_triage_text(
                severity_band=active_injury.severity_band,
                body_part=active_injury.body_part,
                message=str(active_injury.free_text or ""),
            )
            if active_injury is not None
            else None
        )
        activity_stats = tx.execute(
            text(
                "SELECT MAX(local_training_date) AS last_date, "
                "COUNT(*) FILTER (WHERE local_training_date >= :week_start) AS count_7d, "
                "AVG(rpe) FILTER (WHERE local_training_date >= :week_start AND rpe IS NOT NULL) AS avg_rpe_7d "
                "FROM completed_activities WHERE athlete_id = :actor_id "
                "AND deleted_at IS NULL AND local_training_date <= :local_date"
            ),
            {
                "actor_id": actor_id,
                "local_date": local_date,
                "week_start": local_date - timedelta(days=6),
            },
        ).first()
        hr_row = tx.execute(
            text(
                "SELECT AVG((w.metrics->>'avg_hr')::float) AS mean_hr "
                "FROM workout_analyses w "
                "JOIN completed_activities a ON a.id = w.activity_id "
                "WHERE w.athlete_id = :actor_id "
                "AND a.deleted_at IS NULL "
                "AND a.local_training_date BETWEEN :hr_start AND :local_date "
                "AND w.metrics->>'avg_hr' IS NOT NULL"
            ),
            {
                "actor_id": actor_id,
                "local_date": local_date,
                "hr_start": local_date - timedelta(days=27),
            },
        ).first()
        from app.athlete_pace import easy_pace
        easy = easy_pace(tx, actor_id, local_date)
        wellness = get_latest_wellness(tx, actor_id, on_date=local_date)
        days_since_last = (
            float((local_date - activity_stats.last_date).days)
            if activity_stats and activity_stats.last_date is not None
            else None
        )
        session_count_7d = (
            int(activity_stats.count_7d)
            if activity_stats and activity_stats.count_7d is not None
            else None
        )

        weather_state = _weather_from_cache(
            weather.fetched_at if weather else None, now=now_utc
        )
        temperature_c = (
            float(weather.temperature_c)
            if weather is not None
            and weather.temperature_c is not None
            and weather_state != "UNAVAILABLE"
            else None
        )
        if temperature_c is None and profile.city:
            from app.climate_normals import get_climate_normal
            normal = get_climate_normal(profile.city, local_date.month)
            if normal is not None:
                temperature_c = float(normal.mean_c)
                weather_state = "CACHED"

        humidity_pct = (
            float(weather.humidity_pct)
            if weather is not None
            and weather.humidity_pct is not None
            and weather_state != "UNAVAILABLE"
            else None
        )

        climate_reference_c: float | None = None
        if profile.city:
            from app.climate_normals import get_climate_normal

            reference_normal = get_climate_normal(profile.city, local_date.month)
            if reference_normal is not None:
                climate_reference_c = float(reference_normal.mean_c)

        return AthleteFacts(
            local_date=local_date,
            observation_days=int(load.observation_days) if load else 0,
            acute_load=float(load.acute_load) if load else None,
            chronic_load=float(load.chronic_load) if load else None,
            temperature_c=temperature_c,
            humidity_pct=humidity_pct,
            weather_state=weather_state,
            reported_body_part=active_injury.body_part if active_injury else None,
            reported_severity_band=active_injury.severity_band if active_injury else None,
            triage_urgency=injury_triage.urgency if injury_triage is not None else None,
            city=profile.city,
            sex=profile.sex,
            climate_reference_c=climate_reference_c,
            days_since_last_activity=days_since_last,
            session_count_7d=session_count_7d,
            baseline_easy_pace_s_per_km=float(easy["s_per_km"]) if easy else None,
            recent_avg_hr_bpm=(
                round(float(hr_row.mean_hr), 1)
                if hr_row is not None and hr_row.mean_hr is not None
                else None
            ),
            avg_rpe_7d=(
                round(float(activity_stats.avg_rpe_7d), 2)
                if activity_stats is not None and activity_stats.avg_rpe_7d is not None
                else None
            ),
            resting_hr_delta=wellness.resting_hr_delta if wellness is not None else None,
            sleep_hours=wellness.sleep_hours if wellness is not None else None,
        )


_NO_PACE: dict[str, object] = {
    "pace_source": None,
    "target_pace_s_per_km": None,
    "target_pace_range_s_per_km": None,
    "segments": [],
}


def _candidate_pace(item, easy_s_per_km: int | None) -> dict[str, object]:
    """Each run's pace and segments, by rule (app/athlete_pace.py):
    pace_source "athlete_history" | "rule_default"; a rest option has none."""
    if not item.running_allowed:
        return {**_NO_PACE, "segments": []}
    paced = candidate_pace(
        item.workout_type.value, item.duration_minutes, item.distance_km, easy_s_per_km
    )
    return paced if paced is not None else {**_NO_PACE, "segments": []}


def _compute_pre_veto_top_pick(evaluation: ScenarioEvaluation) -> dict[str, object] | None:
    """Counterfactual unconstrained top candidate when triage or WBGT heat vetoed running."""
    from dataclasses import replace
    from app.safety_triage import TriageUrgency

    scenario = evaluation.scenario
    is_heat_veto = evaluation.wbgt_risk_tier in ("VERY_HIGH", "EXTREME_BLACK_FLAG")
    blocked = (TriageUrgency.EMERGENCY, TriageUrgency.PROMPT_CLINICIAN)
    is_triage_veto = (
        scenario.facts.triage_urgency in blocked
        or urgency_from_severity_band(scenario.facts.reported_severity_band) in blocked
        or (not is_heat_veto and scenario.triage_urgency in blocked)
    )
    if not (is_triage_veto or is_heat_veto) or not evaluation.ranked_candidates:
        return None
    veto_reason = (
        f"TRIAGE_{scenario.triage_urgency.value}"
        if is_triage_veto and scenario.triage_urgency is not None
        else f"HEAT_{evaluation.wbgt_risk_tier}"
    )
    live_top = evaluation.ranked_candidates[0]
    overrides: dict[str, object] = {}
    if is_triage_veto:
        overrides.update(
            reported_body_part=None,
            reported_severity_band=None,
            triage_urgency=None,
        )
    if is_heat_veto:
        overrides.update(
            temperature_c=(
                scenario.facts.climate_reference_c
                if scenario.facts.climate_reference_c is not None
                else 20.0
            ),
            humidity_pct=55.0,
            weather_state="CACHED",
        )
    baseline_facts = replace(scenario.facts, **overrides)
    cf_eval = evaluate_scenario(resolve_scenario(baseline_facts, None))
    if not cf_eval.ranked_candidates:
        return None
    cf_top = cf_eval.ranked_candidates[0]
    if cf_top.candidate_id == live_top.candidate_id and cf_top.workout_type == live_top.workout_type:
        return None
    return {
        "candidate_id": cf_top.candidate_id,
        "workout_type": cf_top.workout_type.value,
        "duration_minutes": cf_top.duration_minutes,
        "distance_km": cf_top.distance_km,
        "overridden_by_rule": True,
        "override_reason": veto_reason,
    }


def _serialise(
    evaluation: ScenarioEvaluation, easy_s_per_km: int | None = None
) -> dict[str, object]:
    """The wire shape. `today` and an explored scenario share it exactly.

    `easy_s_per_km` is the Athlete's median easy pace (None: too little
    history), which anchors each candidate's pace band."""
    scenario = evaluation.scenario
    context = scenario.plan_context
    score_by_id = {s.candidate_id: s for s in evaluation.candidate_scores}
    return {
        "local_date": scenario.facts.local_date.isoformat(),
        "ranker_version": evaluation.ranker_version,
        "abstained": evaluation.abstained,
        "abstention_reason": evaluation.abstention_reason,
        "confidence": evaluation.confidence,
        "reason_code": evaluation.reason_code,
        "feature_coverage": dict(evaluation.feature_coverage),
        "pre_veto_top_pick": _compute_pre_veto_top_pick(evaluation),
        "shadow_evaluation": {
            "ranker_version": evaluation.shadow_ranker_version,
            "top_candidate_id": evaluation.shadow_top_candidate_id,
            "used_fallback": evaluation.shadow_used_fallback,
            "candidate_scores": [
                {"candidate_id": score.candidate_id, "score": score.score}
                for score in evaluation.shadow_candidate_scores
            ],
        }
        if evaluation.shadow_ranker_version or evaluation.shadow_used_fallback
        else None,
        "scenario": {
            "label": scenario.label,
            "is_today": scenario.is_today,
            "overridden_fields": list(scenario.overridden_fields),
            "available_minutes": scenario.facts.available_minutes,
            "humidity_pct": scenario.facts.humidity_pct,
            "excluded_by_time_budget": list(evaluation.excluded_by_time_budget),
            "speed_loss_pct": evaluation.speed_loss_pct,
            "wbgt_c": evaluation.wbgt_c,
            "wbgt_risk_tier": evaluation.wbgt_risk_tier,
            "wbgt_speed_loss_pct": evaluation.wbgt_speed_loss_pct,
            "pace_model": evaluation.pace_model if evaluation.wbgt_c is not None else "el_helou_prior",
            "pacing_is_extrapolated": evaluation.pacing_is_extrapolated,
        },
        "inputs": {
            "body_urgency": scenario.facts.triage_urgency.value if scenario.facts.triage_urgency else None,
            "acute_load": context.acute_load,
            "chronic_load": context.chronic_load,
            "acute_chronic_ratio": context.acute_chronic_ratio,
            "observation_days": context.observation_days,
            "days_since_last_activity": context.days_since_last_activity,
            "session_count_7d": context.session_count_7d,
            "temperature_c": context.temperature_c,
            "weather_state": context.weather_state,
            "triage_urgency": (
                scenario.triage_urgency.value if scenario.triage_urgency else None
            ),
        },
        "candidates": [
            {
                "candidate_id": item.candidate_id,
                "workout_type": item.workout_type.value,
                "duration_minutes": item.duration_minutes,
                "distance_km": item.distance_km,
                "running_allowed": item.running_allowed,
                "provenance_rule_ids": list(item.provenance_rule_ids),
                "score": score_by_id[item.candidate_id].score
                if item.candidate_id in score_by_id
                else None,
                "rationale": list(score_by_id[item.candidate_id].rationale)
                if item.candidate_id in score_by_id
                else [],
                **_candidate_pace(item, easy_s_per_km),
            }
            for item in evaluation.ranked_candidates
        ],
    }
