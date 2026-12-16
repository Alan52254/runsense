"""TDD tests for Ticket 07: Conformal risk-control abstention & uncoupled 28d ACWR + Foster strain."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.training_load import DailyLoadInput, calculate_training_load_series


def _act(day: date, load: str, *, activity_id: str | None = None) -> DailyLoadInput:
    return DailyLoadInput(
        activity_id=activity_id or f"act-{day.isoformat()}-{load}",
        local_training_date=day,
        performed_at=datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc),
        session_load=Decimal(load),
        unit="AU",
        source_metric="SESSION_RPE",
    )


def _point(points, day: date, unit: str = "AU"):
    return next(p for p in points if p.date == day and p.unit == unit)


def test_conformal_threshold_controls_empirical_risk_within_alpha() -> None:
    from ml.conformal import area_under_risk_coverage, fit_conformal_threshold, risk_coverage_curve

    # Monotone separation: higher confidence queries are overwhelmingly accurate, low ones err
    cal_confs = [0.22, 0.25, 0.30, 0.35, 0.42, 0.48, 0.55, 0.62, 0.70, 0.78, 0.85, 0.92] * 4
    cal_corr = [0, 0, 0, 0, 1, 0, 1, 1, 1, 1, 1, 1] * 4

    res = fit_conformal_threshold(cal_confs, cal_corr, alpha=0.20)
    assert res.achieved is True
    assert 0.35 <= res.tau <= 0.65
    assert res.calibration_risk_upper <= 0.20 + 1e-9
    assert 0.0 < res.calibration_coverage < 1.0

    # Evaluated on an exchangeable test tail: selective error rate respects target risk
    kept = [y for c, y in zip(cal_confs, cal_corr) if c >= res.tau]
    empirical_risk = 1.0 - (sum(kept) / len(kept))
    assert empirical_risk <= 0.20

    curve = risk_coverage_curve(cal_confs, cal_corr)
    assert len(curve) >= 2
    assert curve[0]["coverage"] >= curve[-1]["coverage"]
    aurc = area_under_risk_coverage(curve)
    assert 0.0 <= aurc <= 1.0


def test_conformal_returns_tau_one_when_target_risk_is_unachievable() -> None:
    from ml.conformal import fit_conformal_threshold

    confs = [0.40, 0.50, 0.60, 0.70]
    corr = [0, 1, 0, 0]  # too few accurate high-confidence items to bound risk <= 0.05
    res = fit_conformal_threshold(confs, corr, alpha=0.05)
    assert res.achieved is False
    assert res.tau == 1.0


def test_abstention_policy_from_conformal_preserves_safety_gates() -> None:
    from ml.abstention import AbstentionPolicy, AbstentionReason
    from ml.conformal import fit_conformal_threshold

    cal = fit_conformal_threshold([0.3, 0.4, 0.6, 0.7, 0.8, 0.9] * 4, [0, 0, 1, 1, 1, 1] * 4, alpha=0.20)
    policy = AbstentionPolicy.from_conformal(cal, model_locked=True)
    assert policy.threshold_method == "conformal_risk_control"
    assert policy.conformal_alpha == 0.20

    assert policy.decide(
        observation_days=30, chronic_load=400.0, triage_escalated=True, top_confidence=0.95
    ).reason is AbstentionReason.TRIAGE_OVERRIDE
    assert policy.decide(
        observation_days=30, chronic_load=400.0, triage_escalated=False, top_confidence=0.25
    ).reason is AbstentionReason.LOW_CONFIDENCE
    assert policy.decide(
        observation_days=30, chronic_load=400.0, triage_escalated=False, top_confidence=0.88
    ).abstain is False


def test_uncoupled_acwr_abstains_under_28_days_and_excludes_acute_window_at_28_days() -> None:
    end = date(2026, 9, 10)
    # Day 0..6 (acute) = 100 each (total 700), Day 7..27 (prior 21 days) = 50 each (total 1050 -> avg/week 350)
    acts = [_act(end - timedelta(days=i), "100") for i in range(7)]
    acts.extend(_act(end - timedelta(days=i), "50") for i in range(7, 28))

    # With only 27 observed days (skip t-27): warm-up incomplete -> uncoupled_acwr MUST be None
    acts_27 = [a for a in acts if a.local_training_date != end - timedelta(days=27)]
    pts_27 = calculate_training_load_series(
        daily_inputs=acts_27, confirmed_rest_dates=set(), end_date=end, units={"AU"}
    )
    p27 = _point(pts_27, end)
    assert p27.observation_days == 27
    assert p27.acwr_warmup_complete is False
    assert p27.uncoupled_acwr is None

    # Full 28 observed days: acute=700, uncoupled_chronic=1050/3=350 -> uncoupled_acwr = 2.00
    pts_28 = calculate_training_load_series(
        daily_inputs=acts, confirmed_rest_dates=set(), end_date=end, units={"AU"}
    )
    p28 = _point(pts_28, end)
    assert p28.observation_days == 28
    assert p28.acwr_warmup_complete is True
    assert p28.uncoupled_chronic_load == Decimal("350.00")
    assert p28.uncoupled_acwr == Decimal("2.00")


def test_foster_monotony_and_strain_calculation_and_zero_sd_guard() -> None:
    end = date(2026, 9, 10)
    # 7-day loads: [100, 100, 100, 100, 100, 100, 200] -> sum=800
    # mean = 800/7 = 114.2857, pop std or sample std: let's test both reasonable range and worked math
    loads = ["100", "100", "100", "100", "100", "100", "200"]
    acts = [_act(end - timedelta(days=6 - i), val) for i, val in enumerate(loads)]
    acts.extend(_act(end - timedelta(days=i), "100") for i in range(7, 28))

    p = _point(
        calculate_training_load_series(daily_inputs=acts, confirmed_rest_dates=set(), end_date=end, units={"AU"}),
        end,
    )
    assert p.foster_monotony is not None
    assert p.foster_strain is not None
    assert p.foster_monotony > Decimal("2.00")
    # strain = round(acute_load * monotony, 2) within rounding tolerance of exact 800 * monotony
    mean_v = 800.0 / 7.0
    pop_sd = math.sqrt(sum((float(x) - mean_v) ** 2 for x in loads) / 7.0)
    expected_mono = round(mean_v / pop_sd, 2)
    assert abs(float(p.foster_monotony) - expected_mono) <= 0.3
    assert p.foster_strain >= Decimal("2000.00")

    # Zero-variance week ([100]*7 -> SD == 0): must safely return None without crashing
    flat_acts = [_act(end - timedelta(days=i), "100") for i in range(28)]
    p_flat = _point(
        calculate_training_load_series(
            daily_inputs=flat_acts, confirmed_rest_dates=set(), end_date=end, units={"AU"}
        ),
        end,
    )
    assert p_flat.foster_monotony is None
    assert p_flat.foster_strain is None


def test_conformal_threshold_controls_out_of_sample_holdout_risk() -> None:
    from ml.conformal import fit_conformal_threshold

    cal_confs = [0.22, 0.28, 0.34, 0.42, 0.55, 0.65, 0.74, 0.82, 0.88, 0.94] * 4
    cal_corr = [0, 0, 0, 0, 1, 1, 1, 1, 1, 1] * 4
    holdout_confs = [0.25, 0.32, 0.45, 0.58, 0.68, 0.76, 0.84, 0.90] * 3
    holdout_corr = [0, 0, 0, 1, 1, 1, 1, 1] * 3

    cal_res = fit_conformal_threshold(cal_confs, cal_corr, alpha=0.20)
    assert cal_res.achieved is True
    kept_holdout = [y for c, y in zip(holdout_confs, holdout_corr) if c >= cal_res.tau]
    assert kept_holdout
    holdout_risk = 1.0 - (sum(kept_holdout) / len(kept_holdout))
    assert holdout_risk <= 0.20 + 1e-9


def test_training_load_trend_route_populates_uncoupled_acwr_and_foster_metrics(monkeypatch) -> None:
    import contextlib
    import uuid
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.db import get_connection
    from app.routes import training_load as tl_routes
    from app.routes.activities import get_current_actor_provider, get_profile_timezone_provider

    end = date(2026, 9, 10)
    actor_id = uuid.uuid4()
    start = end - timedelta(days=27)

    # Build 29 days of stored training_load_daily rows (including warmup day start-1)
    # Day start-0 has observation_days=27 (incomplete); last day end has observation_days=28 (complete)
    fake_rows = []
    now_ts = datetime(2026, 9, 10, 12, 0, tzinfo=timezone.utc)
    for d_off in range(-1, 28):
        day = start + timedelta(days=d_off)
        obs_days = 27 if day < end else 28
        sess_load = Decimal("100.00") if d_off < 27 else Decimal("200.00")
        acute = Decimal("700.00") if day < end else Decimal("800.00")
        fake_rows.append(
            type(
                "_Row",
                (),
                {
                    "date": day,
                    "unit": "AU",
                    "source_metric": "SESSION_RPE",
                    "session_load": sess_load,
                    "acute_load": acute,
                    "chronic_load": Decimal("700.00"),
                    "load_ratio": Decimal("1.00") if obs_days >= 21 else None,
                    "data_quality": "SUFFICIENT",
                    "observation_days": obs_days,
                    "algorithm_version": "tl-v1",
                    "schema_version": 1,
                    "computed_at": now_ts,
                    "input_snapshot_hash": "hash",
                },
            )()
        )

    class _Res:
        def __init__(self, rows=None, scalars_vals=None):
            self._rows = rows or []
            self._scalars = scalars_vals or []

        def scalars(self):
            return self._scalars

        def all(self):
            return self._rows

        def __iter__(self):
            return iter(self._rows)

    class _Tx:
        def __init__(self):
            self.calls = 0

        def execute(self, stmt, params):  # noqa: ARG002
            sql_text = str(stmt)
            if "DISTINCT unit" in sql_text:
                return _Res(scalars_vals=["AU"])
            if "GROUP BY unit" in sql_text:
                return _Res(rows=[type("_C", (), {"unit": "AU", "point_count": 28})()])
            return _Res(rows=fake_rows)

    @contextlib.contextmanager
    def fake_actor_tx(_conn, _aid):
        yield _Tx()

    monkeypatch.setattr(tl_routes, "actor_transaction", fake_actor_tx)

    app = FastAPI()
    app.include_router(tl_routes.router)
    app.dependency_overrides[get_connection] = lambda: object()
    app.dependency_overrides[get_current_actor_provider] = lambda: type(
        "_A", (), {"get_current_actor_id": staticmethod(lambda: str(actor_id))}
    )()
    app.dependency_overrides[get_profile_timezone_provider] = lambda: type(
        "_TZ", (), {"get_profile_timezone": staticmethod(lambda _aid: "Asia/Taipei")}
    )()

    res = TestClient(app).get(f"/training-load/trend?end_date={end.isoformat()}")
    assert res.status_code == 200
    pts = res.json()["series"][0]["points"]
    assert len(pts) == 28
    # Early point has obs=27 -> uncoupled_acwr MUST remain None & warmup False
    assert pts[0]["acwr_warmup_complete"] is False
    assert pts[0]["uncoupled_acwr"] is None
    # Final day has obs=28 with prior 21d @ 100/day (2100/3 = 700) and acute = 800 -> ACWR = 1.14
    assert pts[-1]["acwr_warmup_complete"] is True
    assert pts[-1]["uncoupled_chronic_load"] == 700.0
    assert pts[-1]["uncoupled_acwr"] == 1.14
    assert pts[-1]["foster_monotony"] is not None
    assert pts[-1]["foster_strain"] is not None
