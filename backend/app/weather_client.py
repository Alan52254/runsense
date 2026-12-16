"""OpenWeatherMap HTTP client. See design.md Decision 1/2/10: short timeout,
never raises past this module -- callers get None on any failure and decide
the fallback state themselves (weather.py's LIVE/CACHED/STALE/UNAVAILABLE
logic), rather than this module encoding retry/fallback policy itself.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone

import httpx
from pydantic import BaseModel

logger = logging.getLogger("app.weather_client")

_TIMEOUT_SECONDS = 3.5
_BASE_URL = "https://api.openweathermap.org/data/2.5/weather"

_KNOWN_CITY_COORDINATES: dict[str, tuple[float, float]] = {
    "taipei": (25.0330, 121.5654),
    "台北": (25.0330, 121.5654),
    "臺北": (25.0330, 121.5654),
    "台北市": (25.0330, 121.5654),
    "臺北市": (25.0330, 121.5654),
    "tokyo": (35.6762, 139.6503),
    "東京": (35.6762, 139.6503),
    "東京都": (35.6762, 139.6503),
    "london": (51.5074, -0.1278),
    "倫敦": (51.5074, -0.1278),
    "hsinchu": (24.8138, 120.9675),
    "新竹": (24.8138, 120.9675),
    "新竹市": (24.8138, 120.9675),
    "taichung": (24.1477, 120.6736),
    "台中": (24.1477, 120.6736),
    "臺中": (24.1477, 120.6736),
    "台中市": (24.1477, 120.6736),
    "臺中市": (24.1477, 120.6736),
    "tainan": (22.9997, 120.2270),
    "台南": (22.9997, 120.2270),
    "臺南": (22.9997, 120.2270),
    "台南市": (22.9997, 120.2270),
    "臺南市": (22.9997, 120.2270),
    "kaohsiung": (22.6273, 120.3014),
    "高雄": (22.6273, 120.3014),
    "高雄市": (22.6273, 120.3014),
}


class LiveWeatherReading(BaseModel):
    temperature_c: float
    humidity_pct: float
    observed_at: datetime
    # For app/diurnal_temperature.py's time-of-day estimate -- OpenWeatherMap/Open-Meteo
    # current-weather response already carries these at no extra cost.
    sunrise: datetime
    sunset: datetime
    utc_offset_seconds: int
    wind_speed_m_s: float | None = None
    cloud_cover_pct: float | None = None


_CWA_URL = "https://opendata.cwa.gov.tw/api/v1/rest/datastore/O-A0003-001"
_CWA_CITY_STATION_KEYWORDS: dict[str, tuple[str, ...]] = {
    "taipei": ("臺北", "台北", "臺北市", "台北市"),
    "台北": ("臺北", "台北", "臺北市", "台北市"),
    "臺北": ("臺北", "台北", "臺北市", "台北市"),
    "台北市": ("臺北", "台北", "臺北市", "台北市"),
    "臺北市": ("臺北", "台北", "臺北市", "台北市"),
    "hsinchu": ("新竹", "新竹市", "新竹縣"),
    "新竹": ("新竹", "新竹市", "新竹縣"),
    "新竹市": ("新竹", "新竹市", "新竹縣"),
    "taichung": ("臺中", "台中", "臺中市", "台中市"),
    "台中": ("臺中", "台中", "臺中市", "台中市"),
    "臺中": ("臺中", "台中", "臺中市", "台中市"),
    "台中市": ("臺中", "台中", "臺中市", "台中市"),
    "臺中市": ("臺中", "台中", "臺中市", "台中市"),
    "tainan": ("臺南", "台南", "臺南市", "台南市", "永康"),
    "台南": ("臺南", "台南", "臺南市", "台南市", "永康"),
    "臺南": ("臺南", "台南", "臺南市", "台南市", "永康"),
    "台南市": ("臺南", "台南", "臺南市", "台南市", "永康"),
    "臺南市": ("臺南", "台南", "臺南市", "台南市", "永康"),
    "kaohsiung": ("高雄", "高雄市", "前鎮"),
    "高雄": ("高雄", "高雄市", "前鎮"),
    "高雄市": ("高雄", "高雄市", "前鎮"),
}


def _valid_cwa_float(val: object) -> float | None:
    try:
        num = float(val)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if num <= -50.0:  # CWA uses -99 / -999 sentinels for missing sensors
        return None
    return num


def _fetch_cwa(city: str) -> LiveWeatherReading | None:
    """Central Weather Administration (CWA) O-A0003-001 station adapter for Taiwan cities."""
    api_key = os.environ.get("CWA_API_KEY")
    if not api_key:
        return None
    keywords = _CWA_CITY_STATION_KEYWORDS.get(city.strip().lower()) or _CWA_CITY_STATION_KEYWORDS.get(city.strip())
    if not keywords:
        return None

    try:
        resp = httpx.get(
            _CWA_URL,
            params={"Authorization": api_key, "format": "JSON"},
            timeout=_TIMEOUT_SECONDS,
        )
        if resp.status_code != 200:
            return None
        stations = resp.json().get("records", {}).get("Station", [])
        chosen = None
        for st in stations:
            name = str(st.get("StationName", ""))
            county = str((st.get("GeoInfo") or {}).get("CountyName", ""))
            if name in keywords or county in keywords:
                we = st.get("WeatherElement") or {}
                t = _valid_cwa_float(we.get("AirTemperature"))
                rh = _valid_cwa_float(we.get("RelativeHumidity"))
                if t is not None and rh is not None:
                    chosen = st
                    break
        if chosen is None:
            return None

        we = chosen.get("WeatherElement") or {}
        temp_c = _valid_cwa_float(we.get("AirTemperature"))
        rh_pct = _valid_cwa_float(we.get("RelativeHumidity"))
        wind_ms = _valid_cwa_float(we.get("WindSpeed"))
        obs_str = (chosen.get("ObsTime") or {}).get("DateTime")
        utc_offset_s = 8 * 3600
        tz = timezone(timedelta(seconds=utc_offset_s))
        if obs_str:
            observed_at = datetime.fromisoformat(str(obs_str)).replace(tzinfo=tz).astimezone(timezone.utc)
        else:
            observed_at = datetime.now(timezone.utc)
        local_day = observed_at.astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0)
        sunrise = (local_day + timedelta(hours=6)).astimezone(timezone.utc)
        sunset = (local_day + timedelta(hours=18)).astimezone(timezone.utc)
        if temp_c is None or rh_pct is None:
            return None
        return LiveWeatherReading(
            temperature_c=round(temp_c, 1),
            humidity_pct=round(max(0.0, min(100.0, rh_pct)), 1),
            observed_at=observed_at,
            sunrise=sunrise,
            sunset=sunset,
            utc_offset_seconds=utc_offset_s,
            wind_speed_m_s=round(wind_ms, 2) if wind_ms is not None else None,
            cloud_cover_pct=None,
        )
    except Exception as exc:
        logger.warning("cwa_fetch_failed city=%s reason=%s", city, type(exc).__name__)
        return None


def _fetch_open_meteo(city: str) -> LiveWeatherReading | None:
    norm_city = city.strip().lower()
    coords = _KNOWN_CITY_COORDINATES.get(norm_city) or _KNOWN_CITY_COORDINATES.get(city.strip())
    lat, lon = (0.0, 0.0)

    if coords is not None:
        lat, lon = coords
    else:
        # Fallback to Open-Meteo geocoding
        try:
            geo_resp = httpx.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": city.strip(), "count": 1},
                timeout=_TIMEOUT_SECONDS,
            )
            if geo_resp.status_code == 200:
                results = geo_resp.json().get("results")
                if results:
                    lat = float(results[0]["latitude"])
                    lon = float(results[0]["longitude"])
                else:
                    return None
            else:
                return None
        except Exception:
            return None

    try:
        resp = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,cloud_cover",
                "daily": "sunrise,sunset",
                "wind_speed_unit": "ms",
                "timezone": "auto",
            },
            timeout=_TIMEOUT_SECONDS,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        utc_offset_seconds = int(data.get("utc_offset_seconds", 0))
        tz = timezone(timedelta(seconds=utc_offset_seconds))

        current = data["current"]
        temperature_c = float(current["temperature_2m"])
        humidity_pct = float(current["relative_humidity_2m"])
        wind_raw = current.get("wind_speed_10m")
        cloud_raw = current.get("cloud_cover")
        observed_at = datetime.fromisoformat(current["time"]).replace(tzinfo=tz).astimezone(timezone.utc)

        daily = data.get("daily", {})
        sunrises = daily.get("sunrise", [])
        sunsets = daily.get("sunset", [])

        if sunrises and sunsets:
            sunrise = datetime.fromisoformat(sunrises[0]).replace(tzinfo=tz).astimezone(timezone.utc)
            sunset = datetime.fromisoformat(sunsets[0]).replace(tzinfo=tz).astimezone(timezone.utc)
        else:
            now_utc = datetime.now(timezone.utc)
            sunrise = now_utc.replace(hour=6, minute=0, second=0, microsecond=0)
            sunset = now_utc.replace(hour=18, minute=0, second=0, microsecond=0)

        return LiveWeatherReading(
            temperature_c=round(temperature_c, 1),
            humidity_pct=round(humidity_pct, 1),
            observed_at=observed_at,
            sunrise=sunrise,
            sunset=sunset,
            utc_offset_seconds=utc_offset_seconds,
            wind_speed_m_s=round(float(wind_raw), 2) if wind_raw is not None else None,
            cloud_cover_pct=round(float(cloud_raw), 1) if cloud_raw is not None else None,
        )
    except Exception as exc:
        logger.warning("open_meteo_fetch_failed city=%s reason=%s", city, type(exc).__name__)
        return None


def fetch_live_weather(city: str) -> LiveWeatherReading | None:
    cwa_reading = _fetch_cwa(city)
    if cwa_reading is not None:
        return cwa_reading

    api_key = os.environ.get("OPENWEATHER_API_KEY")
    if api_key:
        try:
            response = httpx.get(
                _BASE_URL,
                params={"q": city, "appid": api_key, "units": "metric"},
                timeout=_TIMEOUT_SECONDS,
            )
            if response.status_code == 200:
                body = response.json()
                wind_val = (body.get("wind") or {}).get("speed")
                cloud_val = (body.get("clouds") or {}).get("all")
                return LiveWeatherReading(
                    temperature_c=body["main"]["temp"],
                    humidity_pct=body["main"]["humidity"],
                    observed_at=datetime.fromtimestamp(body["dt"], tz=timezone.utc),
                    sunrise=datetime.fromtimestamp(body["sys"]["sunrise"], tz=timezone.utc),
                    sunset=datetime.fromtimestamp(body["sys"]["sunset"], tz=timezone.utc),
                    utc_offset_seconds=body["timezone"],
                    wind_speed_m_s=round(float(wind_val), 2) if wind_val is not None else None,
                    cloud_cover_pct=round(float(cloud_val), 1) if cloud_val is not None else None,
                )
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            pass

    # Open-Meteo fallback provides accurate live weather even when no OpenWeather key is set
    return _fetch_open_meteo(city)

