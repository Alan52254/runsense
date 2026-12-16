"""Record exact before/after metrics around XGBoost retraining on real + runner-problem benchmarks.

Usage from `backend/`:
    .venv\\Scripts\\python.exe scripts\\benchmark_retrain_impact.py --record-before
    # ... fix synthetic physiology & retrain ...
    .venv\\Scripts\\python.exe scripts\\benchmark_retrain_impact.py --record-after
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_REPO_ROOT = _BACKEND_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from ml.runner_stress_scenarios import (  # noqa: E402
    DEFAULT_STRESS_COHORT_KWARGS,
    build_diagnostic_stress_probe,
    evaluate_model_on_stress_suite,
    generate_runner_problem_cohort,
)

DEFAULT_MODEL_PATH = _BACKEND_DIR / "app" / "ml_models" / "xgb_plan_ranker.json"
DEFAULT_WEIGHTS_PATH = _BACKEND_DIR / "app" / "ml_models" / "plan_model_weights.json"
DEFAULT_CURVE_PATH = _REPO_ROOT / "docs" / "competition" / "suite_a_conformal_curve.json"
DEFAULT_OUT_PATH = _REPO_ROOT / "docs" / "competition" / "retrain_before_after.json"


def _measure_current(
    model_path: Path,
    weights_path: Path,
    curve_path: Path = DEFAULT_CURVE_PATH,
) -> dict[str, object]:
    holdout_cohort = generate_runner_problem_cohort(**DEFAULT_STRESS_COHORT_KWARGS)
    probe_cohort = build_diagnostic_stress_probe()

    holdout_metrics = evaluate_model_on_stress_suite(model_path, weights_path, cohort=holdout_cohort)
    probe_metrics = evaluate_model_on_stress_suite(model_path, weights_path, cohort=probe_cohort)

    weights = json.loads(weights_path.read_text(encoding="utf-8"))
    suite_a_xgb = weights["evaluation"]["real_garmin_cv"]["models"]["xgboost_calibrated"]
    payload: dict[str, object] = {
        "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        "stress_holdout": holdout_metrics,
        "diagnostic_probe": probe_metrics,
        "real_suite_a_xgb_calibrated": suite_a_xgb,
    }
    if curve_path.exists():
        curve_data = json.loads(curve_path.read_text(encoding="utf-8"))
        payload["real_suite_a_oof"] = {
            "n_oof": curve_data.get("n_oof"),
            "aurc": curve_data.get("aurc"),
            "oof_ece_5bin": curve_data.get("oof_ece_5bin"),
            "reliability_calibrated": curve_data.get("reliability_calibrated"),
        }
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture before/after XGBoost retrain metrics.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--record-before", action="store_true")
    mode.add_argument("--record-after", action="store_true")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    args = parser.parse_args(argv)

    existing: dict[str, object] = {}
    if args.out.exists():
        raw = args.out.read_text(encoding="utf-8").strip()
        if raw:
            existing = json.loads(raw)

    snapshot = _measure_current(DEFAULT_MODEL_PATH, DEFAULT_WEIGHTS_PATH, DEFAULT_CURVE_PATH)
    if args.record_before:
        existing["before_v1"] = snapshot
    else:
        existing["after_v2"] = snapshot

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    tag = "BEFORE_V1" if args.record_before else "AFTER_V2"
    sh = snapshot["stress_holdout"]
    print(
        f"{tag}: top1={sh['top1_accuracy']} mrr={sh['mrr']} ece={sh['ece']} "
        f"unsafe_over_rx={sh['unsafe_over_prescription_rate']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
