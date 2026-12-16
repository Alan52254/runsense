"""TDD gate verifying XGBoost handles real-world runner failure modes safely after retraining."""

from __future__ import annotations

from pathlib import Path
import sys

_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.plan_ranking import MLPlanRanker  # noqa: E402
from app.training_plan_candidates import (  # noqa: E402
    TrainingPlanContext,
    WorkoutType,
    generate_training_plan_candidates,
)
from ml.runner_stress_scenarios import (  # noqa: E402
    DEFAULT_STRESS_COHORT_KWARGS,
    build_diagnostic_stress_probe,
    evaluate_model_on_stress_suite,
    generate_runner_problem_cohort,
)

_MODEL_PATH = _BACKEND_DIR / "app" / "ml_models" / "xgb_plan_ranker.json"
_WEIGHTS_PATH = _BACKEND_DIR / "app" / "ml_models" / "plan_model_weights.json"


def test_runner_problem_cohort_keeps_sex_invariant_per_athlete() -> None:
    cohort = generate_runner_problem_cohort(**DEFAULT_STRESS_COHORT_KWARGS)
    sex_by_group: dict[int, set[float]] = {}
    for row in cohort.rows:
        sex_by_group.setdefault(row.group, set()).add(float(row.features["sex_female"]))

    assert len(sex_by_group) == DEFAULT_STRESS_COHORT_KWARGS["n_athletes"]
    assert all(len(sexes) == 1 for sexes in sex_by_group.values())


def test_xgb_passes_diagnostic_runner_failure_probe() -> None:
    probe = build_diagnostic_stress_probe()
    res = evaluate_model_on_stress_suite(_MODEL_PATH, _WEIGHTS_PATH, cohort=probe)

    assert res["top1_accuracy"] >= 0.66
    assert res["unsafe_over_prescription_rate"] == 0.0
    for arch in (
        "humid_heat",
        "sleep_rhr_deficit",
        "female_humid_soreness",
        "load_spike",
        "soreness_high_hr",
        "healthy_rested",
    ):
        assert res["by_archetype"][arch]["safe_action_rate"] == 1.0


def test_xgb_generalizes_on_heldout_runner_problem_cohort() -> None:
    cohort = generate_runner_problem_cohort(**DEFAULT_STRESS_COHORT_KWARGS)
    res = evaluate_model_on_stress_suite(_MODEL_PATH, _WEIGHTS_PATH, cohort=cohort)

    expected_queries = (
        DEFAULT_STRESS_COHORT_KWARGS["n_athletes"] * DEFAULT_STRESS_COHORT_KWARGS["days_per_athlete"]
    )
    assert res["n_queries"] == expected_queries
    assert res["unsafe_over_prescription_rate"] <= 0.10
    assert res["top1_accuracy"] >= 0.78
    assert res["mrr"] >= 0.88
    assert res["ece"] <= 0.10


def test_production_ml_plan_ranker_uses_wbgt_and_protects_humid_heat() -> None:
    ranker = MLPlanRanker(model_dir=_MODEL_PATH.parent)

    healthy_ctx = TrainingPlanContext(
        triage_urgency=None,
        observation_days=30,
        acute_load=360.0,
        chronic_load=350.0,
        temperature_c=24.0,
        humidity_pct=60.0,
        weather_state="LIVE",
        days_since_last_activity=2.0,
        session_count_7d=4,
        sex="male",
        baseline_easy_pace_s_per_km=330.0,
        recent_avg_hr_bpm=146.0,
        avg_rpe_7d=4.6,
        climate_reference_c=24.0,
        resting_hr_delta=0.0,
        sleep_hours=7.6,
        load_ramp_pct=5.0,
    )
    humid_ctx = TrainingPlanContext(
        triage_urgency=None,
        observation_days=30,
        acute_load=360.0,
        chronic_load=350.0,
        temperature_c=32.0,
        humidity_pct=85.0,
        weather_state="LIVE",
        days_since_last_activity=2.0,
        session_count_7d=4,
        sex="male",
        baseline_easy_pace_s_per_km=330.0,
        recent_avg_hr_bpm=158.0,
        avg_rpe_7d=6.2,
        climate_reference_c=25.5,
        resting_hr_delta=2.0,
        sleep_hours=6.8,
        load_ramp_pct=5.0,
    )

    healthy_res = ranker.rank(healthy_ctx, generate_training_plan_candidates(healthy_ctx))
    humid_res = ranker.rank(humid_ctx, generate_training_plan_candidates(humid_ctx))

    assert healthy_res.ranker_version == MLPlanRanker.version
    assert humid_res.ranker_version == MLPlanRanker.version
    assert not healthy_res.abstained
    assert not humid_res.abstained
    assert healthy_res.selected_candidate.workout_type in {WorkoutType.EASY_RUN, WorkoutType.STEADY_RUN}
    assert humid_res.selected_candidate.workout_type in {WorkoutType.REST_DAY, WorkoutType.RECOVERY_RUN}
