"""Pure unit tests for Liljegren WBGT, Ely 2007 humid-heat pacing, CWA adapter, and WBGT triage."""

from __future__ import annotations

from datetime import date, datetime, timezone
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import weather_client
from app.heat_stress import WbgtRiskTier, estimate_wbgt, stull_wet_bulb_c
from app.routes import weather as weather_route
from app.safety_triage import SafetyTriageInput, TriageUrgency, assess_safety_triage, assess_wbgt_triage
from app.weather_forecast import HourlyForecast
from app.weather_pace import (
    equivalent_speed_loss_pct,
    wbgt_speed_loss_pct,
    wbgt_speed_loss_pct_relative_to_normal,
)


def test_liljegren_matches_published_reference_bounds_within_half_degree() -> None:
    # 1. Indoor / shaded calm baseline (S=0): Stull shade WBGT ~24.61 C at 30C, 50% RH
    shade = estimate_wbgt(30.0, 50.0, wind_speed_m_s=1.0, solar_radiation_w_m2=0.0, solar_zenith_deg=45.0)
    stull_shade_ref = 0.7 * stull_wet_bulb_c(30.0, 50.0) + 0.3 * 30.0
    assert abs(shade.wbgt_c - stull_shade_ref) <= 0.5
    assert shade.method == "liljegren_exact"
    assert shade.is_estimated is False

    # 2. Sunny outdoor benchmark (30C, 60% RH, 2 m/s wind, 600 W/m^2, z=30 deg -> ~28.0-28.3 C)
    moderate_sun = estimate_wbgt(30.0, 60.0, wind_speed_m_s=2.0, solar_radiation_w_m2=600.0, solar_zenith_deg=30.0)
    assert abs(moderate_sun.wbgt_c - 28.2) <= 0.5
    assert moderate_sun.risk_tier == WbgtRiskTier.VERY_HIGH
    assert moderate_sun.globe_temp_c > moderate_sun.air_temp_c

    # 3. Taiwan severe summer midday (34C, 70% RH, 1 m/s wind, 800 W/m^2 -> Black Flag >= 30 C)
    extreme = estimate_wbgt(34.0, 70.0, wind_speed_m_s=1.0, solar_radiation_w_m2=800.0, solar_zenith_deg=20.0)
    assert extreme.wbgt_c >= 33.5
    assert extreme.risk_tier == WbgtRiskTier.EXTREME_BLACK_FLAG


def test_at_28c_air_temp_80_rh_yields_slower_equivalent_pace_than_50_rh() -> None:
    wbgt_50 = estimate_wbgt(28.0, 50.0, wind_speed_m_s=1.5, cloud_cover_pct=30.0, local_hour=18.0)
    wbgt_80 = estimate_wbgt(28.0, 80.0, wind_speed_m_s=1.5, cloud_cover_pct=30.0, local_hour=18.0)

    assert wbgt_80.wbgt_c > wbgt_50.wbgt_c + 2.5
    loss_50 = wbgt_speed_loss_pct(wbgt_50.wbgt_c, baseline_easy_pace_s_per_km=330.0, sex="male")
    loss_80 = wbgt_speed_loss_pct(wbgt_80.wbgt_c, baseline_easy_pace_s_per_km=330.0, sex="male")
    assert loss_80 > loss_50

    eq_50, model_50 = equivalent_speed_loss_pct(wbgt_c=wbgt_50.wbgt_c, temperature_c=28.0)
    eq_80, model_80 = equivalent_speed_loss_pct(wbgt_c=wbgt_80.wbgt_c, temperature_c=28.0)
    assert model_50 == model_80 == "ely_wbgt"
    assert eq_80 > eq_50


def test_ely_2007_slower_runners_lose_more_and_acclimation_discounts_loss() -> None:
    fast_loss = wbgt_speed_loss_pct(26.0, baseline_easy_pace_s_per_km=245.0)
    slow_loss = wbgt_speed_loss_pct(26.0, baseline_easy_pace_s_per_km=410.0)
    assert slow_loss > fast_loss

    unacclimated = wbgt_speed_loss_pct(26.0, baseline_easy_pace_s_per_km=330.0, heat_exposure_days_14d=0)
    acclimated_14d = wbgt_speed_loss_pct(26.0, baseline_easy_pace_s_per_km=330.0, heat_exposure_days_14d=14)
    assert 0 < acclimated_14d < unacclimated
    assert abs((unacclimated - acclimated_14d) / unacclimated - 0.20) < 0.02

    # Optimal WBGT <= 10 C has zero penalty; cooler relative slot produces negative bonus
    assert wbgt_speed_loss_pct(9.5) == 0.0
    assert wbgt_speed_loss_pct_relative_to_normal(20.0, 26.0) < 0.0


def test_missing_radiation_and_cloud_falls_back_cleanly_and_flags_estimated() -> None:
    est = estimate_wbgt(31.0, 75.0, local_hour=14.0)
    assert est.is_estimated is True
    assert est.method == "liljegren_no_radiation_fallback"
    assert est.uncertainty_c >= 1.0
    assert est.wbgt_c > 27.0


def test_cwa_adapter_parses_station_skips_sentinels_and_degrades(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CWA_API_KEY", "CWA-TEST-KEY")
    payload = {
        "records": {
            "Station": [
                {
                    "StationName": "鞍部",
                    "GeoInfo": {"CountyName": "臺北市"},
                    "ObsTime": {"DateTime": "2026-08-25T15:00:00+08:00"},
                    "WeatherElement": {"AirTemperature": -99.0, "RelativeHumidity": -99, "WindSpeed": -99.0},
                },
                {
                    "StationName": "臺北",
                    "GeoInfo": {"CountyName": "臺北市"},
                    "ObsTime": {"DateTime": "2026-08-25T15:00:00+08:00"},
                    "WeatherElement": {"AirTemperature": 33.4, "RelativeHumidity": 72, "WindSpeed": 2.1},
                },
            ]
        }
    }

    class _Resp:
        status_code = 200

        def json(self) -> dict:
            return payload

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _Resp())
    reading = weather_client.fetch_live_weather("Taipei")
    assert reading is not None
    assert reading.temperature_c == 33.4
    assert reading.humidity_pct == 72.0
    assert reading.wind_speed_m_s == 2.1

    # On CWA error + OpenWeather unset + Open-Meteo error -> graceful None
    monkeypatch.delenv("OPENWEATHER_API_KEY", raising=False)
    monkeypatch.setattr(httpx, "get", lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectError("offline")))
    assert weather_client.fetch_live_weather("Taipei") is None


def test_wbgt_safety_triage_tiers_enforce_black_and_red_flags() -> None:
    assert assess_wbgt_triage(26.5) is None

    red = assess_wbgt_triage(28.7)
    assert red is not None
    assert "HEAT_RED_FLAG_WBGT_28" in red.matched_rule_ids
    assert red.running_allowed is True

    black = assess_wbgt_triage(30.4)
    assert black is not None
    assert black.urgency == TriageUrgency.PROMPT_CLINICIAN
    assert "HEAT_BLACK_FLAG_WBGT_30" in black.matched_rule_ids
    assert black.running_allowed is False

    # Never lowers EMERGENCY urgency when combined with red-flag chest pain
    emergency = assess_safety_triage(
        SafetyTriageInput(
            severity_band="MILD",
            body_part="胸口",
            unable_to_bear_weight=False,
            visible_deformity=False,
            uncontrolled_bleeding=False,
            chest_pain_or_breathing_difficulty=True,
            new_numbness_or_weakness=False,
            head_injury_with_neurological_symptoms=False,
            hot_swollen_joint_with_fever=False,
            wbgt_c=31.0,
        )
    )
    assert emergency.urgency == TriageUrgency.EMERGENCY
    assert "HEAT_BLACK_FLAG_WBGT_30" in emergency.matched_rule_ids
    assert emergency.running_allowed is False


def test_weather_route_build_response_uses_hourly_humidity_for_wbgt_slots() -> None:
    now = datetime(2026, 8, 25, 4, 0, tzinfo=timezone.utc)  # 12:00 Taipei
    day = date(2026, 8, 25)
    forecast = HourlyForecast(
        provider="open-meteo",
        fetched_at="2026-08-25T04:00:00+00:00",
        hours={
            (day, 6): (26.5, 88.0, 5.4),
            (day, 12): (33.5, 62.0, 10.8),
            (day, 18): (30.2, 74.0, 7.2),
        },
    )
    resp = weather_route._build_response(
        "LIVE",
        "Taipei",
        "male",
        33.5,
        62.0,
        now,
        datetime(2026, 8, 24, 22, 0, tzinfo=timezone.utc),
        datetime(2026, 8, 25, 10, 0, tzinfo=timezone.utc),
        8 * 3600,
        now,
        [],
        wind_speed_m_s=3.0,
        cloud_cover_pct=35.0,
        hourly_forecast=forecast,
    )
    assert resp.wbgt_c is not None
    assert resp.wbgt_risk_tier is not None
    assert resp.pace_model == "ely_wbgt_with_el_helou_prior"
    slots = {s.label: s for s in resp.time_of_day_estimates}
    assert slots["morning"].humidity_pct == 88.0
    assert slots["midday"].humidity_pct == 62.0
    assert slots["evening"].humidity_pct == 74.0
    assert all(s.wbgt_c is not None and s.wbgt_speed_loss_pct is not None for s in slots.values())
