"""
Live environmental data for any coordinate, from Open-Meteo (free, no key):
  * Air quality  — CAMS atmospheric-composition model (pollutant concentrations)
  * Weather      — temperature, humidity, wind, pressure, rain, convective energy
  * Geocoding    — place-name search

This is the "virtual sensor": real modelled concentrations at a point that
has no physical monitoring station. Gemini then reasons over this data.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from statistics import mean

import httpx

from app.services.aqi_service import calculate_aqi
from app.utils.logging import get_logger

logger = get_logger(__name__)

AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WX_URL = "https://api.open-meteo.com/v1/forecast"
GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"

# Open-Meteo variable -> our pollutant key
AQ_VARS = {
    "pm2_5": "pm25",
    "pm10": "pm10",
    "nitrogen_dioxide": "no2",
    "sulphur_dioxide": "so2",
    "carbon_monoxide": "co",
    "ozone": "o3",
    "ammonia": "nh3",
}
WX_HOURLY = [
    "temperature_2m", "relative_humidity_2m", "precipitation_probability",
    "precipitation", "wind_speed_10m", "wind_gusts_10m", "pressure_msl", "cape",
]
WX_CURRENT = [
    "temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m",
    "wind_gusts_10m", "wind_direction_10m", "pressure_msl", "cloud_cover", "weather_code",
]

# CPCB averaging windows (hours): PM / gases use 24h means, CO & O3 use 8h.
AVG_WINDOW = {"pm25": 24, "pm10": 24, "no2": 24, "so2": 24, "nh3": 24, "co": 8, "o3": 8}

_client: httpx.AsyncClient | None = None


def _http() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=20, headers={"User-Agent": "AeroVir/2.0"})
    return _client


def _to_cpcb_units(key: str, value: float | None) -> float | None:
    """Open-Meteo gives every pollutant in µg/m³; CPCB uses mg/m³ for CO."""
    if value is None:
        return None
    return round(value / 1000.0, 3) if key == "co" else round(value, 1)


def _window_avg(series: list[float | None], end: int, hours: int) -> float | None:
    vals = [v for v in series[max(0, end - hours + 1): end + 1] if v is not None]
    return mean(vals) if vals else None


async def fetch_environment(lat: float, lon: float) -> dict:
    """Current conditions + 24h history + 48h outlook for one coordinate."""
    aq_params = {
        "latitude": lat, "longitude": lon,
        "hourly": ",".join(AQ_VARS) + ",dust,uv_index",
        "current": ",".join(AQ_VARS) + ",us_aqi",
        "past_days": 1, "forecast_days": 3, "timezone": "auto",
    }
    wx_params = {
        "latitude": lat, "longitude": lon,
        "hourly": ",".join(WX_HOURLY),
        "current": ",".join(WX_CURRENT),
        "past_days": 1, "forecast_days": 3, "timezone": "auto",
        "wind_speed_unit": "kmh",
    }
    aq_res, wx_res = await asyncio.gather(
        _http().get(AQ_URL, params=aq_params),
        _http().get(WX_URL, params=wx_params),
    )
    aq_res.raise_for_status()
    wx_res.raise_for_status()
    aq, wx = aq_res.json(), wx_res.json()

    # ---- align hourly series on "now" -------------------------------------
    times: list[str] = aq["hourly"]["time"]
    now_str = aq.get("current", {}).get("time") or datetime.now().strftime("%Y-%m-%dT%H:00")
    now_hour = now_str[:13] + ":00"
    now_idx = times.index(now_hour) if now_hour in times else min(24, len(times) - 1)

    series = {
        key: [_to_cpcb_units(key, v) for v in aq["hourly"].get(var, [None] * len(times))]
        for var, key in AQ_VARS.items()
    }
    wx_times: list[str] = wx["hourly"]["time"]
    wx_idx = wx_times.index(now_hour) if now_hour in wx_times else now_idx

    def wx_at(var: str, offset: int):
        i = wx_idx + offset
        arr = wx["hourly"].get(var, [])
        return arr[i] if 0 <= i < len(arr) else None

    # ---- CPCB-style baseline AQI (now + every 3h for 48h) -------------------
    def averaged_at(idx: int) -> dict:
        return {
            k: (round(a, 3) if k == "co" else round(a, 1)) if (a := _window_avg(s, idx, AVG_WINDOW[k])) is not None else None
            for k, s in series.items()
        }

    baseline_forecast = []
    for h in range(0, 49, 3):
        idx = now_idx + h
        if idx >= len(times):
            break
        aqi, cat = calculate_aqi(averaged_at(idx))
        baseline_forecast.append({"hour": h, "aqi": aqi, "category": cat})

    current_avg = averaged_at(now_idx)
    baseline_aqi, baseline_cat = calculate_aqi(current_avg)

    instant_now = {k: s[now_idx] for k, s in series.items()}
    history_24h = [
        {
            "hours_ago": 24 - i,
            **{k: series[k][now_idx - 24 + i] for k in ("pm25", "pm10", "no2", "o3")},
        }
        for i in range(0, 24, 3) if now_idx - 24 + i >= 0
    ]

    outlook = []
    for h in range(0, 49, 3):
        idx = now_idx + h
        if idx >= len(times):
            break
        outlook.append({
            "hour": h,
            **{k: series[k][idx] for k in ("pm25", "pm10", "no2", "so2", "co", "o3")},
            "temp_c": wx_at("temperature_2m", h),
            "humidity": wx_at("relative_humidity_2m", h),
            "rain_prob": wx_at("precipitation_probability", h),
            "rain_mm": wx_at("precipitation", h),
            "wind_kmh": wx_at("wind_speed_10m", h),
            "gust_kmh": wx_at("wind_gusts_10m", h),
            "pressure_hpa": wx_at("pressure_msl", h),
            "cape": wx_at("cape", h),
        })

    cur_wx = wx.get("current", {})
    next48 = lambda var: [v for h in range(0, 49) if (v := wx_at(var, h)) is not None]  # noqa: E731
    rain_probs, gusts, pressures, capes = (
        next48("precipitation_probability"), next48("wind_gusts_10m"),
        next48("pressure_msl"), next48("cape"),
    )

    return {
        "lat": lat,
        "lon": lon,
        "timezone": aq.get("timezone"),
        "local_time": now_str,
        "elevation_m": wx.get("elevation"),
        "pollutants_now": instant_now,            # instantaneous, CPCB units
        "pollutants_avg": current_avg,           # 24h / 8h CPCB averages
        "us_aqi_now": aq.get("current", {}).get("us_aqi"),
        "baseline_aqi": baseline_aqi,
        "baseline_category": baseline_cat,
        "baseline_forecast": baseline_forecast,
        "weather_now": {
            "temp_c": cur_wx.get("temperature_2m"),
            "humidity": cur_wx.get("relative_humidity_2m"),
            "wind_kmh": cur_wx.get("wind_speed_10m"),
            "gust_kmh": cur_wx.get("wind_gusts_10m"),
            "wind_dir_deg": cur_wx.get("wind_direction_10m"),
            "pressure_hpa": cur_wx.get("pressure_msl"),
            "cloud_cover": cur_wx.get("cloud_cover"),
            "precip_mm": cur_wx.get("precipitation"),
            "weather_code": cur_wx.get("weather_code"),
        },
        "weather_48h_stats": {
            "max_rain_prob": max(rain_probs, default=None),
            "total_rain_mm": round(sum(next48("precipitation")), 1),
            "max_gust_kmh": max(gusts, default=None),
            "min_pressure_hpa": min(pressures, default=None),
            "pressure_drop_hpa": round(pressures[0] - min(pressures), 1) if pressures else None,
            "max_cape": max(capes, default=None),
        },
        "history_24h": history_24h,
        "outlook_3h": outlook,
    }


async def fetch_grid_aqi(lat: float, lon: float, size: int = 5, step: float = 0.15) -> list[dict]:
    """Current AQI on a size×size grid around a point (one batched request)."""
    half = (size - 1) / 2
    pts = [
        (round(lat + (half - y) * step, 4), round(lon + (x - half) * step, 4))
        for y in range(size) for x in range(size)
    ]
    params = {
        "latitude": ",".join(str(p[0]) for p in pts),
        "longitude": ",".join(str(p[1]) for p in pts),
        "current": ",".join(AQ_VARS),
    }
    res = await _http().get(AQ_URL, params=params)
    res.raise_for_status()
    data = res.json()
    if isinstance(data, dict):
        data = [data]

    cells = []
    for (plat, plon), item in zip(pts, data):
        cur = item.get("current", {})
        conc = {key: _to_cpcb_units(key, cur.get(var)) for var, key in AQ_VARS.items()}
        aqi, cat = calculate_aqi(conc)
        cells.append({"lat": plat, "lon": plon, "aqi": aqi, "category": cat})
    return cells


async def geocode(query: str, count: int = 6) -> list[dict]:
    res = await _http().get(GEO_URL, params={"name": query, "count": count, "language": "en"})
    res.raise_for_status()
    out = []
    for r in res.json().get("results", []) or []:
        label = ", ".join(p for p in (r.get("name"), r.get("admin1"), r.get("country")) if p)
        out.append({"name": label, "lat": r["latitude"], "lon": r["longitude"]})
    return out
