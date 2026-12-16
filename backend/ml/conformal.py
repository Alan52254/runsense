"""Distribution-free split conformal risk control & risk-coverage diagnostics.

Replaces uncalibrated fixed confidence cutoffs (e.g. ``min_confidence=0.28``)
with finite-sample conformal risk-control threshold selection per Angelopoulos &
Bates (2023), while documenting clearly that strict exchangeability does not hold
for N=1 sequential time series (hence evaluated with forward/rolling splits).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class ConformalThresholdResult:
    tau: float
    alpha: float
    calibration_coverage: float
    calibration_risk_upper: float
    n_calibration: int
    achieved: bool


def fit_conformal_threshold(
    confidences: Sequence[float],
    correct_flags: Sequence[int | bool],
    *,
    alpha: float = 0.25,
) -> ConformalThresholdResult:
    """Select the smallest confidence threshold tau meeting finite-sample risk <= alpha.

    Uses the conservative finite-sample upper bound on selective risk over items
    with confidence >= tau: ``(1 + sum_{i: c_i >= tau} (1 - y_i)) / (1 + count)``.
    If no threshold achieves risk <= alpha, returns ``tau=1.0, achieved=False``
    so the caller abstains rather than issuing an unguaranteed suggestion.
    """
    if len(confidences) != len(correct_flags):
        raise ValueError("confidences and correct_flags must have identical length")
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must lie strictly in (0, 1)")

    pairs = [(float(c), 1 if int(bool(y)) else 0) for c, y in zip(confidences, correct_flags)]
    n = len(pairs)
    if n == 0:
        return ConformalThresholdResult(
            tau=1.0,
            alpha=float(alpha),
            calibration_coverage=0.0,
            calibration_risk_upper=1.0,
            n_calibration=0,
            achieved=False,
        )

    candidates = sorted({round(c, 6) for c, _ in pairs})
    for tau in candidates:
        kept = [y for c, y in pairs if c >= tau]
        if not kept:
            continue
        errors = sum(1 - y for y in kept)
        # Finite-sample conformal upper risk bound
        risk_upper = (1.0 + errors) / (1.0 + len(kept))
        if risk_upper <= alpha + 1e-12:
            return ConformalThresholdResult(
                tau=float(tau),
                alpha=float(alpha),
                calibration_coverage=round(len(kept) / n, 4),
                calibration_risk_upper=round(risk_upper, 4),
                n_calibration=n,
                achieved=True,
            )

    return ConformalThresholdResult(
        tau=1.0,
        alpha=float(alpha),
        calibration_coverage=0.0,
        calibration_risk_upper=1.0,
        n_calibration=n,
        achieved=False,
    )


def risk_coverage_curve(
    confidences: Sequence[float],
    correct_flags: Sequence[int | bool],
    *,
    thresholds: Sequence[float] | None = None,
) -> list[dict[str, float]]:
    """Compute empirical selective accuracy, selective risk, and coverage across tau."""
    pairs = [(float(c), 1 if int(bool(y)) else 0) for c, y in zip(confidences, correct_flags)]
    n = len(pairs)
    if n == 0:
        return []

    grid = (
        list(thresholds)
        if thresholds is not None
        else sorted({0.0, *{round(c, 4) for c, _ in pairs}})
    )
    points: list[dict[str, float]] = []
    for tau in grid:
        kept = [y for c, y in pairs if c >= tau]
        if not kept:
            continue
        acc = sum(kept) / len(kept)
        points.append(
            {
                "tau": round(float(tau), 4),
                "coverage": round(len(kept) / n, 4),
                "selective_accuracy": round(acc, 4),
                "selective_risk": round(1.0 - acc, 4),
            }
        )
    points.sort(key=lambda pt: (-pt["coverage"], pt["tau"]))
    return points


def area_under_risk_coverage(curve: Sequence[dict[str, float]]) -> float:
    """Trapezoidal Area Under the Risk-Coverage curve (AURC, lower is better)."""
    if not curve:
        return 1.0
    ordered = sorted(curve, key=lambda pt: pt["coverage"])
    if len(ordered) == 1:
        return round(float(ordered[0]["selective_risk"] * ordered[0]["coverage"]), 4)
    area = ordered[0]["coverage"] * ordered[0]["selective_risk"]
    for i in range(1, len(ordered)):
        dc = ordered[i]["coverage"] - ordered[i - 1]["coverage"]
        avg_r = 0.5 * (ordered[i]["selective_risk"] + ordered[i - 1]["selective_risk"])
        area += dc * avg_r
    return round(max(0.0, min(1.0, float(area))), 4)
