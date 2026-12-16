"""Extract genuine Suite A (N=1 Real Garmin) calibration & conformal risk-coverage curve.

Produces `docs/competition/suite_a_conformal_curve.json` directly from Suite A
forward-time cross-validation (`athlete_grouped_forward_splits(..., n_splits=4, gap=2)`)
and `ml.conformal`. Safe to re-run independently whenever the Garmin benchmark or
model pipeline is updated.

Run from `backend/`:
    .venv\\Scripts\\python.exe scripts\\extract_suite_a_conformal.py
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_REPO_ROOT = _BACKEND_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from ml.calibration import expected_calibration_error, reliability_table  # noqa: E402
from ml.conformal import area_under_risk_coverage, fit_conformal_threshold, risk_coverage_curve  # noqa: E402
from ml.splits import assert_forward_time, athlete_grouped_forward_splits  # noqa: E402
from ml.train_xgb_ranker import (  # noqa: E402
    DEFAULT_ABSTENTION_POLICY,
    DEFAULT_GARMIN_ZIP_PATH,
    _build_xgb_classifier,
    _fit_topchoice_platt_calibrator,
    _score_model_on_rows,
    _split_fit_calib_per_source,
    load_garmin_zip_rows,
    vectorize,
)

DEFAULT_OUT_PATH = _REPO_ROOT / "docs" / "competition" / "suite_a_conformal_curve.json"


def build_suite_a_conformal_summary(
    *, garmin_zip_path: Path = DEFAULT_GARMIN_ZIP_PATH, alpha: float = 0.65
) -> dict[str, object]:
    """Compute out-of-fold Suite A conformal risk-coverage curve from real Garmin CV."""
    rows, _stats = load_garmin_zip_rows(garmin_zip_path, group=0, query_id_start=0)
    splits = athlete_grouped_forward_splits(rows, n_splits=4, gap=2)

    cal_confs: list[float] = []
    cal_hits: list[int] = []
    for sp in splits:
        assert_forward_time(rows, sp, gap=2)
        tr = [rows[i] for i in sp.train_indices]
        te = [rows[i] for i in sp.test_indices]
        fit_rows, calib_rows = _split_fit_calib_per_source(tr, 0.25)
        if len({r.label for r in fit_rows}) < 2:
            continue
        clf = _build_xgb_classifier()
        clf.fit(
            np.array([vectorize(r) for r in fit_rows], dtype=float),
            np.array([int(r.label) for r in fit_rows], dtype=int),
            verbose=False,
        )
        calibrator, _ = _fit_topchoice_platt_calibrator(clf, calib_rows)
        _, c_confs, c_hits = _score_model_on_rows(clf, calibrator, te, DEFAULT_ABSTENTION_POLICY)
        cal_confs.extend(c_confs)
        cal_hits.extend(c_hits)

    thresholds = [round(float(x), 2) for x in np.linspace(0.20, 0.72, 14)]
    curve = risk_coverage_curve(cal_confs, cal_hits, thresholds=thresholds)
    aurc = area_under_risk_coverage(curve)
    conformal_res = fit_conformal_threshold(cal_confs, cal_hits, alpha=alpha)
    return {
        "n_oof": len(cal_confs),
        "aurc": aurc,
        "oof_ece_5bin": round(expected_calibration_error(cal_confs, cal_hits, n_bins=5), 4),
        "conformal_alpha_065": conformal_res.__dict__,
        "reliability_calibrated": reliability_table(cal_confs, cal_hits, n_bins=5),
        "risk_coverage_curve": curve,
    }


def main() -> None:
    payload = build_suite_a_conformal_summary()
    DEFAULT_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"WROTE: {DEFAULT_OUT_PATH} (n_oof={payload['n_oof']}, aurc={payload['aurc']})")


if __name__ == "__main__":
    main()
