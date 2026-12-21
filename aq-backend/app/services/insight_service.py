"""
AeroVir insight pipeline:

    coordinate ──► Open-Meteo (live CAMS air quality + weather)   [virtual sensor]
               ──► CPCB baseline AQI + 48h baseline trajectory     [deterministic]
               ──► Gemini reasons over all of it                   [AI prediction]
               ──► validated + merged response                     [never trusts the
                                                                     model blindly]

If Gemini is not configured or fails, the endpoint still answers with the
baseline (source = "baseline") and says why in `warning`.
"""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, timezone

from app.config import settings
from app.services import gemini_service
from app.services.aqi_service import _category, _sub_index, BREAKPOINTS
from app.services.environment_service import fetch_environment
from app.utils.logging import get_logger

logger = get_logger(__name__)

POLLUTANTS = ["pm25", "pm10", "no2", "so2", "co", "o3", "nh3"]
FORECAST_HOURS = list(range(0, 49, 3))

_cache: dict[tuple, tuple[float, dict]] = {}
_locks: dict[tuple, asyncio.Lock] = {}

SYSTEM_PROMPT = """You are AeroVir, an expert atmospheric scientist and air-quality forecaster.
You receive live modelled pollutant concentrations (Copernicus CAMS via Open-Meteo) and
weather data for a coordinate that has no physical monitoring station. Your job is to act
as a *virtual sensor* and forecaster:

* Estimate the current Indian National AQI (CPCB NAQI, 0-500) and the pollutant
  concentrations a ground station at this exact point would report. CAMS is a coarse
  (~10-40 km) model: correct it using local context you know (urban density, traffic,
  industry, crop-residue burning season, dust, coastal/sea-breeze effects, elevation,
  season, time of day, festivals). Stay close to the data when you have no reason to deviate.
* Forecast AQI every 3 hours for the next 48 hours, accounting for boundary-layer
  dynamics (night-time inversions trap pollution, afternoon mixing disperses it),
  wind, rain washout, and humidity.
* Assess weather hazards (heavy rain, thunderstorms, tropical cyclone) from the
  weather data, the location, and the season. Cyclone probability must be near 0
  far inland or out of season unless the data clearly shows a deep low.
* Explain the main drivers and give practical health advice.

Units: PM2.5, PM10, NO2, SO2, O3, NH3 in µg/m³; CO in mg/m³.
Reply with ONE JSON object only — no markdown, no commentary."""

OUTPUT_SPEC = """Return JSON with exactly this shape:
{
  "location_name": "short human place name for the coordinate, e.g. 'Connaught Place, New Delhi'",
  "aqi": <int 0-500, CPCB NAQI now>,
  "confidence": <int 50-99, how confident you are in the current estimate>,
  "dominant_pollutant": "<one of pm25|pm10|no2|so2|co|o3|nh3>",
  "pollutants": {"pm25": n, "pm10": n, "no2": n, "so2": n, "co": n, "o3": n, "nh3": n},
  "forecast": [{"hour": 0, "aqi": n}, {"hour": 3, "aqi": n}, ... up to {"hour": 48, "aqi": n}]  (17 entries),
  "hazard": {
    "rain_probability": <int 0-100, chance of significant rain in next 48h>,
    "thunderstorm_probability": <int 0-100>,
    "cyclone_probability": <int 0-100>,
    "spread_radius_km": <int, likely impact radius if a cyclone/severe storm develops, else 0>,
    "summary": "1-2 sentences on the hazard outlook"
  },
  "drivers": [
    {"name": "short factor name", "impact": <float -1..1, + pushes AQI up, - pulls it down>,
     "explanation": "one short sentence"}
  ]  (4-6 entries, sorted by |impact| descending),
  "health": {
    "general": "advice for the general public (1-2 sentences)",
    "sensitive": "advice for children, elderly, asthma/heart patients (1-2 sentences)",
    "activities": ["3-4 short concrete recommendations"],
    "mask_recommended": <true|false>,
    "best_time_outdoors": "e.g. 'Today 2-5 PM' based on your forecast"
  },
  "summary": "2-3 sentence plain-language explanation of current air quality and the trend"
}"""


# ───────────────────────── helpers ──────────────────────────
def _num(v, lo: float, hi: float, default=None):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if f != f:  # NaN
        return default
    return max(lo, min(hi, f))


def _dominant(pollutants: dict) -> str | None:
    best, best_si = None, -1.0
    for k, v in pollutants.items():
        if k in BREAKPOINTS and v is not None:
            si = _sub_index(v, BREAKPOINTS[k]) or 0
            if si > best_si:
                best, best_si = k, si
    return best


def _compact_env(env: dict, name_hint: str | None) -> dict:
    """What Gemini sees — trimmed to keep the prompt small."""
    return {
        "coordinate": {"lat": env["lat"], "lon": env["lon"], "elevation_m": env["elevation_m"]},
        "name_hint": name_hint,
        "local_time": env["local_time"],
        "timezone": env["timezone"],
        "pollutants_now_instant": env["pollutants_now"],
        "pollutants_cpcb_averaged": env["pollutants_avg"],
        "baseline_cpcb_aqi": env["baseline_aqi"],
        "us_aqi_now": env["us_aqi_now"],
        "weather_now": env["weather_now"],
        "weather_48h_stats": env["weather_48h_stats"],
        "last_24h_every_3h": env["history_24h"],
        "next_48h_every_3h": env["outlook_3h"],
        "baseline_aqi_trajectory": [{"hour": p["hour"], "aqi": p["aqi"]} for p in env["baseline_forecast"]],
    }


# ───────────────────── baseline (no-AI) path ─────────────────────
_HEALTH_BY_CATEGORY = {
    "Good": ("Air quality is good — enjoy outdoor activities.", "No special precautions needed.", False),
    "Satisfactory": ("Air quality is acceptable for most people.",
                     "Unusually sensitive people should limit prolonged heavy exertion.", False),
    "Moderate": ("Reduce prolonged or heavy outdoor exertion.",
                 "People with asthma, heart disease, children and older adults should limit time outdoors.", False),
    "Poor": ("Avoid prolonged outdoor exertion; prefer indoor activities.",
             "Sensitive groups should stay indoors and keep reliever medication handy.", True),
    "Very Poor": ("Avoid outdoor activity; use an N95 mask if you must go out.",
                  "Sensitive groups should remain indoors with air purification if possible.", True),
    "Severe": ("Health emergency conditions — stay indoors with windows closed.",
               "Sensitive groups must avoid all outdoor exposure and seek care for symptoms.", True),
}


def _baseline_insight(env: dict) -> dict:
    aqi = env["baseline_aqi"]
    cat = env["baseline_category"]
    stats = env["weather_48h_stats"]
    pol = env["pollutants_avg"]

    drivers = []
    for k, v in pol.items():
        if k in BREAKPOINTS and v is not None:
            si = _sub_index(v, BREAKPOINTS[k]) or 0
            drivers.append({"name": f"{k.upper().replace('25', '2.5')} level", "impact": round(min(1.0, si / 500), 2),
                            "explanation": f"Sub-index {round(si)} from {v} {'mg/m³' if k == 'co' else 'µg/m³'}."})
    wind = env["weather_now"].get("wind_kmh") or 0
    drivers.append({"name": "Wind speed", "impact": -round(min(1.0, wind / 40), 2),
                    "explanation": f"{wind} km/h wind helps disperse pollutants."})
    drivers.sort(key=lambda d: abs(d["impact"]), reverse=True)

    rain = int(stats.get("max_rain_prob") or 0)
    gust = stats.get("max_gust_kmh") or 0
    drop = stats.get("pressure_drop_hpa") or 0
    cyclone = int(max(0, min(60, (gust - 50) * 0.8 + drop * 3))) if gust > 50 else 0
    general, sensitive, mask = _HEALTH_BY_CATEGORY.get(cat, _HEALTH_BY_CATEGORY["Moderate"])
    best = min(env["baseline_forecast"], key=lambda p: p["aqi"]) if env["baseline_forecast"] else None

    return {
        "location_name": None,
        "aqi": aqi,
        "confidence": 70,
        "dominant_pollutant": _dominant(pol),
        "pollutants": pol,
        "forecast": [{"hour": p["hour"], "aqi": p["aqi"]} for p in env["baseline_forecast"]],
        "hazard": {
            "rain_probability": rain,
            "thunderstorm_probability": int(min(100, (stats.get("max_cape") or 0) / 25)),
            "cyclone_probability": cyclone,
            "spread_radius_km": 0,
            "summary": f"Up to {rain}% chance of rain and gusts to {round(gust)} km/h over the next 48 hours.",
        },
        "drivers": drivers[:6],
        "health": {
            "general": general,
            "sensitive": sensitive,
            "activities": [],
            "mask_recommended": mask,
            "best_time_outdoors": f"In about {best['hour']} h (AQI ~{best['aqi']})" if best else "",
        },
        "summary": f"Baseline CPCB AQI computed from CAMS model concentrations: {aqi} ({cat}).",
    }


# ───────────────────── validation / merge ─────────────────────
def _merge(ai: dict, env: dict) -> dict:
    """Take Gemini's answer, clamp everything, and fall back field-by-field."""
    base = _baseline_insight(env)

    aqi = _num(ai.get("aqi"), 0, 500)
    aqi = int(round(aqi)) if aqi is not None else base["aqi"]

    pollutants = {}
    ai_pol = ai.get("pollutants") or {}
    for k in POLLUTANTS:
        hi = 50 if k == "co" else 2000
        v = _num(ai_pol.get(k), 0, hi)
        pollutants[k] = round(v, 2 if k == "co" else 1) if v is not None else base["pollutants"].get(k)

    by_hour = {}
    for p in ai.get("forecast") or []:
        if isinstance(p, dict):
            h, v = _num(p.get("hour"), 0, 48), _num(p.get("aqi"), 0, 500)
            if h is not None and v is not None:
                by_hour[int(h)] = int(round(v))
    base_by_hour = {p["hour"]: p["aqi"] for p in base["forecast"]}
    forecast = []
    for h in FORECAST_HOURS:
        v = aqi if h == 0 else by_hour.get(h, base_by_hour.get(h))
        if v is not None:
            forecast.append({"hour": h, "aqi": v})

    hz = ai.get("hazard") or {}
    bhz = base["hazard"]
    hazard = {
        "rain_probability": int(_num(hz.get("rain_probability"), 0, 100, bhz["rain_probability"])),
        "thunderstorm_probability": int(_num(hz.get("thunderstorm_probability"), 0, 100,
                                             bhz["thunderstorm_probability"])),
        "cyclone_probability": int(_num(hz.get("cyclone_probability"), 0, 100, bhz["cyclone_probability"])),
        "spread_radius_km": int(_num(hz.get("spread_radius_km"), 0, 1000, 0)),
        "summary": str(hz.get("summary") or bhz["summary"])[:500],
    }

    drivers = []
    for d in ai.get("drivers") or []:
        if isinstance(d, dict) and d.get("name"):
            drivers.append({
                "name": str(d["name"])[:60],
                "impact": round(_num(d.get("impact"), -1, 1, 0.0), 2),
                "explanation": str(d.get("explanation") or "")[:200],
            })
    drivers.sort(key=lambda d: abs(d["impact"]), reverse=True)

    h = ai.get("health") or {}
    bh = base["health"]
    activities = [str(a)[:140] for a in (h.get("activities") or []) if a][:5]
    health = {
        "general": str(h.get("general") or bh["general"])[:400],
        "sensitive": str(h.get("sensitive") or bh["sensitive"])[:400],
        "activities": activities,
        "mask_recommended": bool(h.get("mask_recommended", bh["mask_recommended"])),
        "best_time_outdoors": str(h.get("best_time_outdoors") or bh["best_time_outdoors"])[:120],
    }

    dom = ai.get("dominant_pollutant")
    return {
        "location_name": (str(ai["location_name"])[:80] if ai.get("location_name") else None),
        "aqi": aqi,
        "confidence": int(_num(ai.get("confidence"), 0, 100, 75)),
        "dominant_pollutant": dom if dom in POLLUTANTS else _dominant(pollutants),
        "pollutants": pollutants,
        "forecast": forecast,
        "hazard": hazard,
        "drivers": drivers[:6] or base["drivers"],
        "health": health,
        "summary": str(ai.get("summary") or base["summary"])[:800],
    }


def _finalize(core: dict, env: dict, *, source: str, warning: str | None) -> dict:
    hz = core["hazard"]
    return {
        **core,
        "category": _category(core["aqi"]),
        "forecast": [{**p, "category": _category(p["aqi"])} for p in core["forecast"]],
        "hazard": {
            **hz,
            "rain_alert": hz["rain_probability"] >= 60,
            "storm_alert": hz["thunderstorm_probability"] >= 50,
            "cyclone_alert": hz["cyclone_probability"] >= 30,
            "wind_speed_kmh": env["weather_now"].get("wind_kmh"),
            "gust_kmh": env["weather_48h_stats"].get("max_gust_kmh"),
            "pressure_hpa": env["weather_now"].get("pressure_hpa"),
            "total_rain_mm_48h": env["weather_48h_stats"].get("total_rain_mm"),
        },
        "baseline": {
            "aqi": env["baseline_aqi"],
            "category": env["baseline_category"],
            "forecast": [{"hour": p["hour"], "aqi": p["aqi"]} for p in env["baseline_forecast"]],
            "pollutants": env["pollutants_avg"],
            "us_aqi": env["us_aqi_now"],
        },
        "weather": env["weather_now"],
        "lat": env["lat"],
        "lon": env["lon"],
        "local_time": env["local_time"],
        "source": source,
        "model": gemini_service.active_model() if source == "gemini" else None,
        "warning": warning,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


# ───────────────────────── public API ─────────────────────────
async def get_insight(lat: float, lon: float, name_hint: str | None = None,
                      refresh: bool = False) -> dict:
    key = (round(lat, 2), round(lon, 2))
    lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:  # concurrent requests for the same spot share one Gemini call
        hit = _cache.get(key)
        if hit and not refresh and time.time() - hit[0] < settings.INSIGHT_CACHE_TTL_S:
            return {**hit[1], "cached": True}

        env = await fetch_environment(lat, lon)

        source, warning = "baseline", None
        if not gemini_service.is_configured():
            core = _baseline_insight(env)
            warning = "Gemini is not configured (GEMINI_API_KEY missing) — showing the CAMS/CPCB baseline."
        else:
            try:
                prompt = (
                    "Live data for the coordinate (JSON):\n"
                    + json.dumps(_compact_env(env, name_hint), separators=(",", ":"))
                    + "\n\n" + OUTPUT_SPEC
                )
                text = await gemini_service.generate(prompt, system=SYSTEM_PROMPT, json_mode=True,
                                                     temperature=0.3)
                core = _merge(gemini_service.parse_json(text), env)
                source = "gemini"
            except gemini_service.GeminiError as e:
                logger.warning(f"Gemini prediction failed, using baseline: {e}")
                core, warning = _baseline_insight(env), f"{e} Showing the CAMS/CPCB baseline instead."

        if name_hint:
            core["location_name"] = name_hint
        result = _finalize(core, env, source=source, warning=warning)
        if source == "gemini":
            _cache[key] = (time.time(), result)
        return {**result, "cached": False}


ASK_SYSTEM = """You are AeroVir's air-quality and health assistant. Answer the user's question
using the location's current prediction (JSON) you are given. Be specific, practical and concise
(at most ~150 words, short paragraphs or bullets, plain text — no markdown headings). If the
question needs medical judgement, give general guidance and suggest consulting a doctor.
If the question is unrelated to air quality, weather, health or the environment, politely say
you can only help with those topics."""


async def ask(lat: float, lon: float, question: str, name_hint: str | None = None) -> dict:
    if not gemini_service.is_configured():
        raise gemini_service.GeminiError("The AI assistant needs GEMINI_API_KEY in aq-backend/.env.")
    insight = await get_insight(lat, lon, name_hint)
    context = {k: insight[k] for k in ("location_name", "aqi", "category", "dominant_pollutant",
                                       "pollutants", "forecast", "hazard", "health", "weather",
                                       "local_time", "summary")}
    prompt = (f"Current prediction for the user's location:\n{json.dumps(context, separators=(',', ':'))}"
              f"\n\nUser question: {question}")
    answer = await gemini_service.generate(prompt, system=ASK_SYSTEM, temperature=0.5)
    return {"answer": answer.strip(), "model": gemini_service.active_model()}
