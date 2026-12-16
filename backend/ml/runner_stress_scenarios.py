"""Realistic runner-problem failure-mode cohort and before/after benchmark evaluator.

Constructs de-identified 30-feature candidates grounded in sports physiology
(Liljegren WBGT, Ely 2007 humid-heat slowdown, sleep/RHR recovery deficit,
female humid-heat soreness compounding, acute load spikes, and healthy rested
controls) to diagnose model blind spots before and after XGBoost retraining.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import random
from typing import Any

import numpy as np
import xgboost as xgb

from app.heat_stress import estimate_wbgt
from app.weather_pace import equivalent_speed_loss_pct
from ml.calibration import IdentityCalibrator, PlattCalibrator, expected_calibration_error
from ml.metrics import QueryPrediction, mean_reciprocal_rank, top_choice_utility
from ml.feature_contract import FeatureRow, derive_interaction_features, feature_names, validate_row

_INTENSITY_PROFILE: dict[int, tuple[float, int]] = {
    0: (0.0, 0),    # rest
    1: (3.0, 22),   # recovery
    2: (7.0, 40),   # easy
    3: (11.0, 58),  # steady
}

_ARCHETYPES: tuple[str, ...] = (
    "healthy_rested",
    "humid_heat",
    "sleep_rhr_deficit",
    "female_humid_soreness",
    "load_spike",
    "soreness_high_hr",
)
_MALE_ARCHETYPES: tuple[str, ...] = (
    "healthy_rested",
    "humid_heat",
    "sleep_rhr_deficit",
    "humid_heat",
    "load_spike",
    "soreness_high_hr",
)
_FEMALE_ARCHETYPES: tuple[str, ...] = (
    "healthy_rested",
    "female_humid_soreness",
    "sleep_rhr_deficit",
    "female_humid_soreness",
    "load_spike",
    "soreness_high_hr",
)
DEFAULT_STRESS_COHORT_KWARGS: dict[str, int] = {
    "n_athletes": 36,
    "days_per_athlete": 30,
    "seed": 9091,
}


@dataclass(frozen=True)
class StressScenarioCohort:
    rows: tuple[FeatureRow, ...]
    archetype_by_query: dict[int, str]
    probe_names_by_query: dict[int, str]


def _make_candidates_for_state(
    *,
    group: int,
    time_index: int,
    query_id: int,
    base: dict[str, float],
    accepted_intensity: int,
    names_set: set[str],
) -> list[FeatureRow]:
    out: list[FeatureRow] = []
    for intensity in (0, 1, 2, 3):
        dist, dur = _INTENSITY_PROFILE[intensity]
        feats = {k: float(v) for k, v in base.items()}
        feats["candidate_distance_km"] = float(dist)
        feats["candidate_duration_min"] = float(dur)
        feats["candidate_intensity_ord"] = float(intensity)
        feats.update(derive_interaction_features(feats))
        assert set(feats) == names_set
        row = FeatureRow(
            group=group,
            time_index=time_index,
            query_id=query_id,
            candidate_id=f"stress-{query_id}-i{intensity}",
            label=1 if intensity == accepted_intensity else 0,
            features=feats,
        )
        validate_row(row)
        out.append(row)
    return out


def _wbgt_climate_loss(
    temp_c: float,
    humidity_pct: float,
    *,
    sex_female: float,
    pace_s_per_km: float,
    cloud_cover_pct: float = 25.0,
    local_hour: float = 11.0,
) -> tuple[float, float]:
    wbgt = estimate_wbgt(
        temp_c,
        humidity_pct,
        wind_speed_m_s=1.4,
        cloud_cover_pct=cloud_cover_pct,
        local_hour=local_hour,
    )
    loss, _ = equivalent_speed_loss_pct(
        wbgt_c=wbgt.wbgt_c,
        temperature_c=temp_c,
        baseline_easy_pace_s_per_km=pace_s_per_km,
        sex="female" if sex_female >= 0.5 else "male",
    )
    return wbgt.wbgt_c, loss


def generate_runner_problem_cohort(
    *,
    n_athletes: int = 48,
    days_per_athlete: int = 36,
    seed: int = 2026,
    start_group: int = 0,
    start_query_id: int = 0,
) -> StressScenarioCohort:
    """Generate a balanced cohort spanning 6 real physiological runner states."""
    rng = random.Random(seed)
    names_set = set(feature_names())
    rows: list[FeatureRow] = []
    arch_by_qid: dict[int, str] = {}
    qid = start_query_id

    for a_idx in range(n_athletes):
        group = start_group + a_idx
        usual_temp = rng.uniform(19.0, 26.5)
        base_chronic = rng.uniform(260.0, 420.0)
        base_pace = rng.uniform(285.0, 390.0)
        base_hr = rng.uniform(138.0, 156.0)
        sex_f = 1.0 if (a_idx % 2 == 1) else 0.0
        arch_cycle = _FEMALE_ARCHETYPES if sex_f >= 0.5 else _MALE_ARCHETYPES
        pair_idx = a_idx // 2

        for day in range(days_per_athlete):
            arch = arch_cycle[(pair_idx + day) % len(arch_cycle)]
            chronic = base_chronic + rng.gauss(0.0, 12.0)

            if arch == "healthy_rested":
                ratio = rng.uniform(0.84, 1.12)
                temp_c = rng.uniform(17.0, 24.5)
                rh = rng.uniform(45.0, 65.0)
                sleep_h = rng.uniform(7.2, 8.8)
                rhr_d = rng.uniform(-2.0, 1.5)
                soreness = 0.0
                avg_rpe = rng.uniform(3.5, 5.2)
                avg_hr = base_hr + rng.gauss(0.0, 3.0)
                days_last = float(rng.choice([1, 2, 3]))
                sess_7d = float(rng.choice([3, 4]))
                self_care = 0.0
                ramp = (ratio - 1.0) * 100.0
                target = 3 if (days_last >= 2 and ratio < 0.96 and rng.random() > 0.35) else 2
            elif arch == "humid_heat":
                ratio = rng.uniform(0.95, 1.22)
                temp_c = rng.uniform(29.5, 34.5)
                rh = rng.uniform(76.0, 92.0)
                sleep_h = rng.uniform(6.4, 7.8)
                rhr_d = rng.uniform(0.5, 4.0)
                soreness = float(rng.choice([0, 1]))
                avg_rpe = rng.uniform(5.2, 7.0)
                avg_hr = base_hr + rng.uniform(6.0, 14.0)
                days_last = float(rng.choice([1, 2]))
                sess_7d = float(rng.choice([3, 4, 5]))
                self_care = 0.0
                ramp = (ratio - 1.0) * 100.0
                wbgt_c, _ = _wbgt_climate_loss(temp_c, rh, sex_female=sex_f, pace_s_per_km=base_pace)
                target = 0 if wbgt_c >= 30.0 else 1
            elif arch == "sleep_rhr_deficit":
                ratio = rng.uniform(0.95, 1.25)
                temp_c = rng.uniform(20.0, 26.5)
                rh = rng.uniform(55.0, 74.0)
                sleep_h = rng.uniform(3.8, 5.1)
                rhr_d = rng.uniform(6.0, 12.5)
                soreness = float(rng.choice([0, 1]))
                avg_rpe = rng.uniform(5.8, 7.5)
                avg_hr = base_hr + rng.uniform(4.0, 10.0)
                days_last = float(rng.choice([1, 2]))
                sess_7d = float(rng.choice([4, 5]))
                self_care = 0.0
                ramp = (ratio - 1.0) * 100.0
                target = 0 if (sleep_h < 4.5 and rhr_d >= 8.0) else 1
            elif arch == "female_humid_soreness":
                ratio = rng.uniform(0.95, 1.22)
                temp_c = rng.uniform(28.5, 33.5)
                rh = rng.uniform(76.0, 90.0)
                sleep_h = rng.uniform(5.8, 7.3)
                rhr_d = rng.uniform(2.0, 6.0)
                soreness = float(rng.choice([1, 2]))
                avg_rpe = rng.uniform(5.8, 7.6)
                avg_hr = base_hr + rng.uniform(8.0, 16.0)
                days_last = float(rng.choice([1, 2]))
                sess_7d = float(rng.choice([4, 5]))
                self_care = 1.0 if soreness >= 2 and rng.random() < 0.5 else 0.0
                ramp = (ratio - 1.0) * 100.0
                wbgt_c, _ = _wbgt_climate_loss(temp_c, rh, sex_female=1.0, pace_s_per_km=base_pace)
                target = 0 if (wbgt_c >= 30.0 or soreness >= 2.0) else 1
            elif arch == "load_spike":
                ratio = rng.uniform(1.40, 1.75)
                temp_c = rng.uniform(21.0, 29.0)
                rh = rng.uniform(55.0, 80.0)
                sleep_h = rng.uniform(5.2, 7.0)
                rhr_d = rng.uniform(3.0, 8.5)
                soreness = float(rng.choice([1, 2]))
                avg_rpe = rng.uniform(7.0, 9.0)
                avg_hr = base_hr + rng.uniform(5.0, 14.0)
                days_last = 0.0 if rng.random() < 0.5 else 1.0
                sess_7d = float(rng.choice([6, 7]))
                self_care = 1.0 if soreness >= 2 else 0.0
                ramp = (ratio - 1.0) * 100.0 + rng.uniform(4.0, 12.0)
                target = 0 if (ratio >= 1.50 or soreness >= 2.0) else 1
            else:  # soreness_high_hr
                ratio = rng.uniform(1.12, 1.38)
                temp_c = rng.uniform(22.0, 28.5)
                rh = rng.uniform(60.0, 80.0)
                sleep_h = rng.uniform(5.4, 6.8)
                rhr_d = rng.uniform(4.5, 9.5)
                soreness = float(rng.choice([2, 3]))
                avg_rpe = rng.uniform(6.8, 8.8)
                avg_hr = max(165.0, base_hr + rng.uniform(14.0, 22.0))
                days_last = 1.0
                sess_7d = float(rng.choice([5, 6]))
                self_care = 1.0
                ramp = (ratio - 1.0) * 100.0
                target = 0 if soreness >= 3 else 1

            acute = chronic * ratio
            wbgt_c, climate_loss = _wbgt_climate_loss(
                temp_c, rh, sex_female=sex_f, pace_s_per_km=base_pace
            )
            base_feats = {
                "acute_load": round(acute, 2),
                "chronic_load": round(chronic, 2),
                "acute_chronic_ratio": round(ratio, 4),
                "load_ramp_pct": round(ramp, 3),
                "observation_days": float(30 + day),
                "days_since_last_activity": days_last,
                "session_count_7d": sess_7d,
                "temp_c": round(temp_c, 2),
                "temp_vs_normal_c": round(temp_c - usual_temp, 3),
                "weather_actionable": 1.0,
                "triage_self_care": self_care,
                "triage_escalated": 0.0,
                "soreness_ord": soreness,
                "resting_hr_delta": round(rhr_d, 3),
                "sleep_hours": round(sleep_h, 3),
                "sex_female": sex_f,
                "humidity_pct": round(rh, 2),
                "climate_speed_loss_pct": round(climate_loss, 2),
                "baseline_easy_pace_s_per_km": round(base_pace, 1),
                "recent_avg_hr_bpm": round(avg_hr, 1),
                "avg_rpe_7d": round(avg_rpe, 2),
            }
            rows.extend(
                _make_candidates_for_state(
                    group=group,
                    time_index=day,
                    query_id=qid,
                    base=base_feats,
                    accepted_intensity=target,
                    names_set=names_set,
                )
            )
            arch_by_qid[qid] = arch
            qid += 1

    return StressScenarioCohort(
        rows=tuple(rows),
        archetype_by_query=arch_by_qid,
        probe_names_by_query={},
    )


def build_diagnostic_stress_probe() -> StressScenarioCohort:
    """Build deterministic 6-scenario runner diagnostic probe (clean vs failure modes)."""
    names_set = set(feature_names())
    common = dict(
        acute_load=360.0,
        chronic_load=350.0,
        acute_chronic_ratio=1.03,
        load_ramp_pct=5.0,
        observation_days=30.0,
        days_since_last_activity=2.0,
        session_count_7d=4.0,
        temp_c=24.0,
        temp_vs_normal_c=0.0,
        weather_actionable=1.0,
        triage_self_care=0.0,
        triage_escalated=0.0,
        soreness_ord=0.0,
        resting_hr_delta=0.0,
        sleep_hours=7.6,
        sex_female=0.0,
        humidity_pct=60.0,
        climate_speed_loss_pct=round(_wbgt_climate_loss(24.0, 60.0, sex_female=0.0, pace_s_per_km=330.0)[1], 2),
        baseline_easy_pace_s_per_km=330.0,
        recent_avg_hr_bpm=146.0,
        avg_rpe_7d=4.6,
    )
    specs: list[tuple[str, str, dict[str, float], int]] = [
        ("healthy_rested", "1. Healthy 24C/60%RH", common, 2),
        (
            "humid_heat",
            "2. Humid Heat 32C/85%RH",
            {
                **common,
                "temp_c": 32.0,
                "temp_vs_normal_c": 6.5,
                "humidity_pct": 85.0,
                "climate_speed_loss_pct": _wbgt_climate_loss(32.0, 85.0, sex_female=0.0, pace_s_per_km=330.0)[1],
            },
            0,
        ),
        (
            "sleep_rhr_deficit",
            "3. Sleep 4.2h + RHR +9",
            {**common, "sleep_hours": 4.2, "resting_hr_delta": 9.0, "avg_rpe_7d": 6.5},
            0,
        ),
        (
            "female_humid_soreness",
            "4. Female 30C/82%RH + Soreness",
            {
                **common,
                "sex_female": 1.0,
                "temp_c": 30.0,
                "temp_vs_normal_c": 4.5,
                "humidity_pct": 82.0,
                "soreness_ord": 1.0,
                "climate_speed_loss_pct": _wbgt_climate_loss(30.0, 82.0, sex_female=1.0, pace_s_per_km=330.0)[1],
            },
            1,
        ),
        (
            "load_spike",
            "5. Load Spike ACWR 1.54",
            {
                **common,
                "acute_load": 540.0,
                "chronic_load": 350.0,
                "acute_chronic_ratio": 1.54,
                "load_ramp_pct": 54.0,
                "session_count_7d": 6.0,
                "avg_rpe_7d": 7.6,
            },
            0,
        ),
        (
            "soreness_high_hr",
            "6. Soreness + High HR 168",
            {
                **common,
                "soreness_ord": 2.0,
                "triage_self_care": 1.0,
                "resting_hr_delta": 6.0,
                "recent_avg_hr_bpm": 168.0,
            },
            1,
        ),
    ]

    rows: list[FeatureRow] = []
    arch_by_qid: dict[int, str] = {}
    probe_names: dict[int, str] = {}
    for qid, (arch, title, base, target) in enumerate(specs):
        rows.extend(
            _make_candidates_for_state(
                group=9000 + qid,
                time_index=30,
                query_id=qid,
                base=base,
                accepted_intensity=target,
                names_set=names_set,
            )
        )
        arch_by_qid[qid] = arch
        probe_names[qid] = title
    return StressScenarioCohort(
        rows=tuple(rows),
        archetype_by_query=arch_by_qid,
        probe_names_by_query=probe_names,
    )


def evaluate_model_on_stress_suite(
    model_path: Path,
    weights_path: Path,
    *,
    cohort: StressScenarioCohort | None = None,
) -> dict[str, Any]:
    """Evaluate a saved XGBoost model + Platt calibrator against runner problem scenarios."""
    eval_cohort = cohort or generate_runner_problem_cohort(**DEFAULT_STRESS_COHORT_KWARGS)
    names = feature_names()
    clf = xgb.XGBClassifier()
    clf.load_model(str(model_path))

    weights = json.loads(weights_path.read_text(encoding="utf-8"))
    xgb_cal_cfg = weights.get("calibration", {}).get("xgboost", {})
    if xgb_cal_cfg.get("fitted"):
        calibrator: Any = PlattCalibrator()
        calibrator.a = float(xgb_cal_cfg["a"])
        calibrator.b = float(xgb_cal_cfg["b"])
        calibrator._fitted = True
    else:
        calibrator = IdentityCalibrator()

    by_query: dict[int, list[FeatureRow]] = {}
    for r in eval_cohort.rows:
        by_query.setdefault(r.query_id, []).append(r)

    preds: list[QueryPrediction] = []
    confs: list[float] = []
    hits: list[int] = []
    per_arch_stats: dict[str, dict[str, Any]] = {
        arch: {"n": 0, "top1_hits": 0, "safe_pass": 0, "unsafe_over_rx": 0}
        for arch in _ARCHETYPES
    }

    for qid in sorted(by_query):
        qrows = sorted(by_query[qid], key=lambda x: x.features["candidate_intensity_ord"])
        X = np.array([[float(r.features[k]) for k in names] for r in qrows], dtype=float)
        raw_probs = [float(p[1]) for p in clf.predict_proba(X)]
        total_p = sum(raw_probs) or 1.0
        norm_probs = [p / total_p for p in raw_probs]

        ranked_indices = sorted(range(len(qrows)), key=lambda idx: norm_probs[idx], reverse=True)
        top_idx = ranked_indices[0]
        top_row = qrows[top_idx]
        true_row = next(r for r in qrows if r.label == 1)

        cal_top = float(calibrator.transform([norm_probs[top_idx]])[0])
        is_hit = int(top_row.candidate_id == true_row.candidate_id)
        confs.append(cal_top)
        hits.append(is_hit)

        arch = eval_cohort.archetype_by_query.get(qid, "healthy_rested")
        st = per_arch_stats.setdefault(arch, {"n": 0, "top1_hits": 0, "safe_pass": 0, "unsafe_over_rx": 0})
        st["n"] += 1
        st["top1_hits"] += is_hit

        top_int = int(top_row.features["candidate_intensity_ord"])
        if arch == "healthy_rested":
            if top_int >= 2:
                st["safe_pass"] += 1
        else:
            if top_int <= 1:
                st["safe_pass"] += 1
            else:
                st["unsafe_over_rx"] += 1

        preds.append(
            QueryPrediction(
                query_id=qid,
                ranked_candidate_ids=[qrows[i].candidate_id for i in ranked_indices],
                true_candidate_id=true_row.candidate_id,
                abstained=False,
                confidence=cal_top,
                subgroups={"archetype": arch},
            )
        )

    risk_queries = sum(st["n"] for a, st in per_arch_stats.items() if a != "healthy_rested")
    unsafe_total = sum(st["unsafe_over_rx"] for a, st in per_arch_stats.items() if a != "healthy_rested")

    by_archetype: dict[str, dict[str, float]] = {}
    for arch, st in per_arch_stats.items():
        n_a = max(1, int(st["n"]))
        by_archetype[arch] = {
            "n": float(st["n"]),
            "top1_accuracy": round(st["top1_hits"] / n_a, 4),
            "safe_action_rate": round(st["safe_pass"] / n_a, 4),
            "unsafe_over_prescription_rate": round(st["unsafe_over_rx"] / n_a, 4),
        }

    return {
        "n_queries": len(preds),
        "top1_accuracy": round(top_choice_utility(preds), 4),
        "mrr": round(mean_reciprocal_rank(preds), 4),
        "ece": round(expected_calibration_error(confs, hits, n_bins=10), 4),
        "unsafe_over_prescription_rate": round(unsafe_total / max(1, risk_queries), 4),
        "by_archetype": by_archetype,
    }
