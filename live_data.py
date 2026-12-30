"""Live external data for GB Tourism AI Guide — free, no API key.

Sources (all Open-Meteo, no key, no card):
- Weather forecast API: current conditions + 3-day forecast + sunrise/sunset
- Air-quality API: US AQI + PM2.5

Every function fails gracefully (returns None) so the chatbot keeps
working if the network/API is unavailable. Live values are always
returned with the API's own observation timestamp — never invented.
"""

from __future__ import annotations

import re
from datetime import datetime

import requests

TIMEOUT = 10
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

# name -> (latitude, longitude)
PLACES: dict[str, tuple[float, float]] = {
    "Skardu": (35.297, 75.633),
    "Gilgit": (35.920, 74.314),
    "Hunza": (36.316, 74.650),          # Karimabad
    "Karimabad": (36.316, 74.650),
    "Khaplu": (35.166, 76.333),
    "Shigar": (35.423, 75.742),
    "Deosai": (34.950, 75.500),
    "Fairy Meadows": (35.387, 74.586),
    "Naltar": (36.167, 74.167),
    "Ghizer": (36.233, 73.750),         # Gahkuch
    "Gahkuch": (36.233, 73.750),
    "Chilas": (35.417, 74.100),
    "Astore": (35.367, 74.867),
    "Khunjerab": (36.850, 75.417),
    "Passu": (36.467, 74.900),
    "Attabad": (36.350, 74.867),
    "Shangrila": (35.433, 75.483),
    "Satpara": (35.233, 75.633),
    "Rama": (35.333, 74.800),
}

WMO_CODES = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "depositing rime fog",
    51: "light drizzle", 53: "moderate drizzle", 55: "dense drizzle",
    56: "light freezing drizzle", 57: "dense freezing drizzle",
    61: "slight rain", 63: "moderate rain", 65: "heavy rain",
    66: "light freezing rain", 67: "heavy freezing rain",
    71: "slight snowfall", 73: "moderate snowfall", 75: "heavy snowfall",
    77: "snow grains",
    80: "slight rain showers", 81: "moderate rain showers",
    82: "violent rain showers", 85: "slight snow showers",
    86: "heavy snow showers",
    95: "thunderstorm", 96: "thunderstorm with slight hail",
    99: "thunderstorm with heavy hail",
}

WEATHER_WORDS = (
    "weather", "temperature", "temp ", "forecast", "rain", "snow",
    "sunny", "cloudy", "cold", "hot", "wind", "humidity", "sunrise",
    "sunset", "air quality", "aqi", "pollution", "mausam", "barish",
    "baraf", "sardi", "garmi", "dhoop",
)


def detect_place(question: str) -> str | None:
    q = question.lower()
    for name in sorted(PLACES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(name.lower())}\b", q):
            return name
    return None


def is_weather_question(question: str) -> bool:
    q = question.lower()
    return any(w in q for w in WEATHER_WORDS)


def _get(url: str, params: dict) -> dict | None:
    try:
        r = requests.get(url, params=params, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


def fetch_weather(place: str) -> dict | None:
    """Current conditions + 3-day forecast + sunrise/sunset for a place."""
    if place not in PLACES:
        return None
    lat, lon = PLACES[place]
    data = _get(FORECAST_URL, {
        "latitude": lat, "longitude": lon,
        "current": ("temperature_2m,relative_humidity_2m,apparent_temperature,"
                    "weather_code,wind_speed_10m,precipitation"),
        "daily": ("weather_code,temperature_2m_max,temperature_2m_min,"
                  "precipitation_probability_max,sunrise,sunset"),
        "forecast_days": 3,
        "timezone": "Asia/Karachi",
    })
    if not data or "current" not in data:
        return None
    cur, daily = data["current"], data.get("daily", {})
    days = []
    for i, date in enumerate(daily.get("time", [])):
        days.append({
            "date": date,
            "condition": WMO_CODES.get(daily["weather_code"][i], "unknown"),
            "max_c": daily["temperature_2m_max"][i],
            "min_c": daily["temperature_2m_min"][i],
            "rain_chance_pct": daily.get("precipitation_probability_max", [None] * 3)[i],
            "sunrise": (daily.get("sunrise") or [None] * 3)[i],
            "sunset": (daily.get("sunset") or [None] * 3)[i],
        })
    return {
        "place": place,
        "observed_at": cur.get("time"),  # Asia/Karachi, from the API itself
        "temperature_c": cur.get("temperature_2m"),
        "feels_like_c": cur.get("apparent_temperature"),
        "humidity_pct": cur.get("relative_humidity_2m"),
        "condition": WMO_CODES.get(cur.get("weather_code"), "unknown"),
        "wind_kmh": cur.get("wind_speed_10m"),
        "precipitation_mm": cur.get("precipitation"),
        "days": days,
        "source": "Open-Meteo (live)",
    }


def fetch_air_quality(place: str) -> dict | None:
    if place not in PLACES:
        return None
    lat, lon = PLACES[place]
    data = _get(AIR_URL, {
        "latitude": lat, "longitude": lon,
        "current": "us_aqi,pm2_5",
        "timezone": "Asia/Karachi",
    })
    if not data or "current" not in data:
        return None
    cur = data["current"]
    return {
        "place": place,
        "observed_at": cur.get("time"),
        "us_aqi": cur.get("us_aqi"),
        "pm2_5": cur.get("pm2_5"),
        "source": "Open-Meteo Air Quality (live)",
    }


def _fmt_time(iso: str | None) -> str:
    if not iso:
        return "—"
    try:
        return datetime.fromisoformat(iso).strftime("%d %b %Y, %I:%M %p PKT")
    except ValueError:
        return iso


def _fmt_clock(iso: str | None) -> str:
    if not iso:
        return "—"
    try:
        return datetime.fromisoformat(iso).strftime("%I:%M %p")
    except ValueError:
        return iso


def weather_markdown(w: dict, air: dict | None = None) -> str:
    """Human-readable live weather block with timestamp + source."""
    lines = [
        f"**Live weather — {w['place']}** "
        f"(observed {_fmt_time(w['observed_at'])}, source: {w['source']})",
        "",
        f"- **Now:** {w['temperature_c']}°C, {w['condition']} "
        f"(feels like {w['feels_like_c']}°C)",
        f"- **Humidity:** {w['humidity_pct']}% · "
        f"**Wind:** {w['wind_kmh']} km/h · "
        f"**Precipitation:** {w['precipitation_mm']} mm",
    ]
    if air and air.get("us_aqi") is not None:
        lines.append(
            f"- **Air quality:** US AQI {air['us_aqi']} "
            f"(PM2.5 {air['pm2_5']} µg/m³, {air['source']})")
    if w["days"]:
        lines += ["", "**Next 3 days:**"]
        for d in w["days"]:
            rain = (f", rain chance {d['rain_chance_pct']}%"
                    if d["rain_chance_pct"] is not None else "")
            lines.append(
                f"- {d['date']}: {d['condition']}, "
                f"{d['min_c']}°C to {d['max_c']}°C{rain}; "
                f"sunrise {_fmt_clock(d['sunrise'])}, "
                f"sunset {_fmt_clock(d['sunset'])}")
    lines += ["",
              "_Live data can change quickly in the mountains — "
              "check again before travelling._"]
    return "\n".join(lines)
