"""Physical Wet-Bulb Globe Temperature (WBGT) estimation for humid-heat running safety.

Implements the physical outdoor WBGT energy-balance model of Liljegren et al. (2008)
["Modeling the Wet Bulb Globe Temperature Using Standard Meteorological Measurements",
J. Occup. Environ. Hyg. 5(10): 645-655], solving both:
  1. Natural wet-bulb temperature (T_nw) on a 7 mm x 25.4 mm cylindrical wick, and
  2. Black globe temperature (T_g) on a 50.8 mm matte-black copper sphere.

When measured solar irradiance is absent, solar load is either estimated from
cloud cover + solar zenith angle (forecast uncertainty ~0.7 C per NOAA), or falls
back safely to a Stull (2011) thermodynamic wet-bulb shade/daylight estimate flagged
`is_estimated=True` with wider uncertainty (1.2 C). Simplified linear sWBGT formulas
are intentionally avoided because they systematically overestimate heat stress in
humid-tropical conditions such as Taiwan summers (GeoHealth 2023).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import math

_SIGMA = 5.670374419e-8  # Stefan-Boltzmann constant, W / (m^2 K^4)
_CP_AIR = 1005.0  # Dry air specific heat at constant pressure, J / (kg K)
_HVAP = 2.45e6  # Latent heat of vaporization of water, J / kg
_MW_RATIO = 0.622  # Molar mass ratio H2O / dry air
_PR = 0.71  # Prandtl number for air
_SC = 0.60  # Schmidt number for water vapor in air
_D_GLOBE_M = 0.0508  # Standard 2-inch (50.8 mm) Vernon black globe diameter
_D_WICK_M = 0.007  # Natural wet-bulb cylindrical cotton wick diameter (7 mm)
_L_WICK_M = 0.0254  # Natural wet-bulb wick wetted length (25.4 mm)
_MIN_WIND_MS = 0.13  # Liljegren (2008) minimum convective airflow floor
_SOLAR_CONSTANT = 1367.0  # Extraterrestrial solar flux, W / m^2


class WbgtRiskTier(StrEnum):
    """Sports-medicine WBGT risk bands aligned with IOC 2023 / World Athletics."""

    LOW = "LOW"  # < 21.0 C
    MODERATE = "MODERATE"  # 21.0 - 24.9 C
    HIGH = "HIGH"  # 25.0 - 27.9 C
    VERY_HIGH = "VERY_HIGH"  # 28.0 - 29.9 C (Red flag caution)
    EXTREME_BLACK_FLAG = "EXTREME_BLACK_FLAG"  # >= 30.0 C (World Athletics Black Flag)


@dataclass(frozen=True)
class WbgtEstimate:
    wbgt_c: float
    natural_wet_bulb_c: float
    globe_temp_c: float
    air_temp_c: float
    humidity_pct: float
    risk_tier: WbgtRiskTier
    method: str
    is_estimated: bool
    uncertainty_c: float


def wbgt_risk_tier(wbgt_c: float) -> WbgtRiskTier:
    if wbgt_c >= 30.0:
        return WbgtRiskTier.EXTREME_BLACK_FLAG
    if wbgt_c >= 28.0:
        return WbgtRiskTier.VERY_HIGH
    if wbgt_c >= 25.0:
        return WbgtRiskTier.HIGH
    if wbgt_c >= 21.0:
        return WbgtRiskTier.MODERATE
    return WbgtRiskTier.LOW


def _saturation_vapor_pressure_hpa(temp_c: float) -> float:
    """Buck (1981) saturation vapor pressure over liquid water in hPa."""
    return 6.1121 * math.exp((18.678 - temp_c / 234.5) * temp_c / (257.14 + temp_c))


def stull_wet_bulb_c(air_temp_c: float, humidity_pct: float) -> float:
    """Thermodynamic wet-bulb temperature (C) via Stull (2011, J. Appl. Meteor. Climatol.)."""
    rh = max(1.0, min(100.0, float(humidity_pct)))
    t = float(air_temp_c)
    return (
        t * math.atan(0.151977 * math.sqrt(rh + 8.313659))
        + math.atan(t + rh)
        - math.atan(rh - 1.676331)
        + 0.00391838 * (rh ** 1.5) * math.atan(0.023101 * rh)
        - 4.686035
    )


def _solar_zenith_from_hour(local_hour: float | None) -> float:
    """Smooth diurnal zenith approximation (min ~15 deg at solar noon, >=90 at night)."""
    if local_hour is None:
        return 35.0
    hour = float(local_hour) % 24.0
    if hour <= 6.0 or hour >= 18.0:
        return 90.0
    # 06:00 -> 90 deg, 12:00 -> ~15 deg, 18:00 -> 90 deg
    day_frac = (hour - 12.0) / 6.0
    return 15.0 + 75.0 * (day_frac * day_frac)


def _estimate_solar_from_cloud(cloud_cover_pct: float, zenith_deg: float) -> float:
    """Kasten & Czeplak (1980) clear-sky + cloud-cover horizontal solar estimate (W/m^2)."""
    if zenith_deg >= 89.0:
        return 0.0
    cza = max(0.0, math.cos(math.radians(zenith_deg)))
    clear_sky = 990.0 * (cza ** 1.15) - 30.0
    clear_sky = max(0.0, clear_sky)
    cloud_frac = max(0.0, min(1.0, float(cloud_cover_pct) / 100.0))
    return max(0.0, clear_sky * (1.0 - 0.75 * (cloud_frac ** 3.4)))


def _direct_beam_fraction(solar_wm2: float, cza: float) -> float:
    """Erbs et al. (1982) diffuse-to-global decomposition into direct-beam fraction f_db."""
    if solar_wm2 <= 1.0 or cza <= 0.05:
        return 0.0
    kt = max(0.0, min(1.0, solar_wm2 / (_SOLAR_CONSTANT * cza)))
    if kt <= 0.22:
        diffuse = 1.0 - 0.09 * kt
    elif kt <= 0.80:
        diffuse = 0.9511 - 0.1604 * kt + 4.388 * kt**2 - 16.638 * kt**3 + 12.336 * kt**4
    else:
        diffuse = 0.165
    return max(0.0, min(0.85, 1.0 - diffuse))


def _solve_globe_temp_c(
    *,
    ta_k: float,
    eps_a: float,
    h_cg: float,
    solar_wm2: float,
    f_db: float,
    cza: float,
    surface_albedo: float,
) -> float:
    eps_g = 0.95
    alpha_sw_g = 0.95  # matte black sphere (1 - 0.05 globe albedo)
    s_factor = (f_db / (4.0 * cza) + 0.5 * (1.0 - f_db) + 0.5 * surface_albedo) if solar_wm2 > 0.0 else 0.0
    rhs = 0.5 * _SIGMA * (ta_k**4) * (1.0 + eps_a) + (alpha_sw_g / eps_g) * solar_wm2 * s_factor

    def residual(tg_k: float) -> float:
        return _SIGMA * (tg_k**4) + (h_cg / eps_g) * (tg_k - ta_k) - rhs

    lo, hi = ta_k - 15.0, ta_k + 50.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if residual(mid) < 0.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi) - 273.15


def _solve_natural_wet_bulb_c(
    *,
    ta_k: float,
    ea_hpa: float,
    eps_a: float,
    h_cw: float,
    solar_wm2: float,
    f_db: float,
    cza: float,
    sin_z: float,
    surface_albedo: float,
    pressure_hpa: float,
) -> float:
    eps_w = 0.95
    alpha_sw_w = 0.60  # clean white cotton wick absorptivity (~1 - 0.40 albedo)
    dir_cyl = (
        (sin_z / math.pi + (_D_WICK_M / (4.0 * _L_WICK_M)) * cza) / cza
        if (solar_wm2 > 0.0 and cza > 0.05)
        else 0.0
    )
    s_factor = (
        (alpha_sw_w / eps_w) * (f_db * dir_cyl + 0.5 * (1.0 - f_db) + 0.5 * surface_albedo)
        if solar_wm2 > 0.0
        else 0.0
    )
    rad_in = 0.5 * _SIGMA * (ta_k**4) * (1.0 + eps_a) + solar_wm2 * s_factor

    def balance(tnw_k: float) -> float:
        tnw_c = tnw_k - 273.15
        es_w = _saturation_vapor_pressure_hpa(tnw_c)
        evap_dt = (
            (_HVAP / _CP_AIR)
            * _MW_RATIO
            * ((_PR / _SC) ** 0.56)
            * (es_w - ea_hpa)
            / max(10.0, pressure_hpa - es_w)
        )
        rad_net = eps_w * (rad_in - _SIGMA * (tnw_k**4))
        return h_cw * (ta_k - tnw_k - evap_dt) + rad_net

    lo, hi = 235.0, ta_k + 15.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if balance(mid) > 0.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi) - 273.15


def estimate_wbgt(
    air_temp_c: float,
    humidity_pct: float,
    *,
    wind_speed_m_s: float | None = None,
    solar_radiation_w_m2: float | None = None,
    cloud_cover_pct: float | None = None,
    solar_zenith_deg: float | None = None,
    local_hour: float | None = None,
    pressure_hpa: float = 1013.25,
    surface_albedo: float = 0.25,
) -> WbgtEstimate:
    """Estimate outdoor WBGT (C) and clinical heat risk tier.

    Uses full Liljegren (2008) physics when solar irradiance or cloud cover is
    available; degrades to a Stull (2011) thermodynamic fallback flagged
    `is_estimated=True` when neither radiation nor cloud cover is supplied.
    """
    ta_c = float(air_temp_c)
    rh_pct = max(1.0, min(100.0, float(humidity_pct)))

    if solar_radiation_w_m2 is None and cloud_cover_pct is None:
        tw_c = stull_wet_bulb_c(ta_c, rh_pct)
        # Shade / overcast baseline plus modest daytime solar bump when local_hour is sunny midday
        hour = None if local_hour is None else float(local_hour) % 24.0
        day_solar_bump = 0.0
        if hour is not None and 7.0 <= hour <= 17.0:
            # Peak ~1.2 C bump around midday when radiation telemetry is missing
            day_solar_bump = max(0.0, 1.2 * math.sin(math.pi * (hour - 7.0) / 10.0))
        wbgt_c = round(0.7 * tw_c + 0.3 * ta_c + day_solar_bump, 2)
        return WbgtEstimate(
            wbgt_c=wbgt_c,
            natural_wet_bulb_c=round(tw_c, 2),
            globe_temp_c=round(ta_c + (day_solar_bump / 0.2 if day_solar_bump else 0.0), 2),
            air_temp_c=round(ta_c, 2),
            humidity_pct=round(rh_pct, 1),
            risk_tier=wbgt_risk_tier(wbgt_c),
            method="liljegren_no_radiation_fallback",
            is_estimated=True,
            uncertainty_c=1.2,
        )

    zenith = float(solar_zenith_deg) if solar_zenith_deg is not None else _solar_zenith_from_hour(local_hour)
    zenith = max(0.0, min(90.0, zenith))

    if solar_radiation_w_m2 is not None:
        solar_wm2 = max(0.0, float(solar_radiation_w_m2))
        method = "liljegren_exact"
        is_estimated = False
        uncertainty_c = 0.3
    else:
        solar_wm2 = _estimate_solar_from_cloud(float(cloud_cover_pct), zenith)
        method = "liljegren_cloud_estimated"
        is_estimated = True
        # Matches NOAA operational forecast WBGT MAE ~0.68 C rounded to 0.7 C
        uncertainty_c = 0.7

    ta_k = ta_c + 273.15
    ea_hpa = (rh_pct / 100.0) * _saturation_vapor_pressure_hpa(ta_c)
    u = max(_MIN_WIND_MS, float(wind_speed_m_s) if wind_speed_m_s is not None else 1.5)

    k_air = 0.02624 * (ta_k / 300.0) ** 0.85
    nu_air = 1.568e-5 * (ta_k / 300.0) ** 1.7
    eps_a = min(0.98, 0.575 * (max(0.1, ea_hpa) ** 0.143))

    cza = max(0.05, math.cos(math.radians(zenith))) if solar_wm2 > 0.0 else 0.0
    sin_z = math.sin(math.radians(zenith)) if solar_wm2 > 0.0 else 0.0
    f_db = _direct_beam_fraction(solar_wm2, cza) if solar_wm2 > 0.0 else 0.0

    re_g = u * _D_GLOBE_M / nu_air
    nu_g = 2.0 + 0.6 * (re_g**0.5) * (_PR ** (1.0 / 3.0))
    h_cg = k_air * nu_g / _D_GLOBE_M
    tg_c = _solve_globe_temp_c(
        ta_k=ta_k,
        eps_a=eps_a,
        h_cg=h_cg,
        solar_wm2=solar_wm2,
        f_db=f_db,
        cza=cza,
        surface_albedo=surface_albedo,
    )

    re_w = u * _D_WICK_M / nu_air
    nu_w = 0.281 * (re_w**0.6) * (_PR**0.44)
    h_cw = k_air * nu_w / _D_WICK_M
    tnw_c = _solve_natural_wet_bulb_c(
        ta_k=ta_k,
        ea_hpa=ea_hpa,
        eps_a=eps_a,
        h_cw=h_cw,
        solar_wm2=solar_wm2,
        f_db=f_db,
        cza=cza,
        sin_z=sin_z,
        surface_albedo=surface_albedo,
        pressure_hpa=pressure_hpa,
    )

    wbgt_c = round(0.7 * tnw_c + 0.2 * tg_c + 0.1 * ta_c, 2)
    return WbgtEstimate(
        wbgt_c=wbgt_c,
        natural_wet_bulb_c=round(tnw_c, 2),
        globe_temp_c=round(tg_c, 2),
        air_temp_c=round(ta_c, 2),
        humidity_pct=round(rh_pct, 1),
        risk_tier=wbgt_risk_tier(wbgt_c),
        method=method,
        is_estimated=is_estimated,
        uncertainty_c=uncertainty_c,
    )
