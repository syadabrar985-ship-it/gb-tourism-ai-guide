"""Live external data for GB Tourism AI Guide — free, no API key.

Sources (all free, no key, no card):
- Open-Meteo weather forecast API: current conditions + 5-day forecast
  + sunrise/sunset
- Open-Meteo air-quality API: US AQI + PM2.5
- Google News RSS search (GDELT API as fallback): recent road/news
  headlines for Gilgit-Baltistan, the Karakoram Highway and Skardu.
  Headlines are shown with source, date and link exactly as published;
  road open/closed status is never inferred or invented.

Every function fails gracefully (returns None) so the chatbot keeps
working if the network/API is unavailable. Live values are always
returned with the API's own observation timestamp — never invented.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

import requests

TIMEOUT = 10
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
GOOGLE_NEWS_RSS = "https://news.google.com/rss/search"
GDELT_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
PKT = timezone(timedelta(hours=5))
NEWS_HEADERS = {"User-Agent": "Mozilla/5.0 (GB Tourism AI Guide)"}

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
    """Current conditions + 5-day forecast + sunrise/sunset for a place."""
    if place not in PLACES:
        return None
    lat, lon = PLACES[place]
    data = _get(FORECAST_URL, {
        "latitude": lat, "longitude": lon,
        "current": ("temperature_2m,relative_humidity_2m,apparent_temperature,"
                    "weather_code,wind_speed_10m,precipitation"),
        "daily": ("weather_code,temperature_2m_max,temperature_2m_min,"
                  "precipitation_probability_max,sunrise,sunset"),
        "forecast_days": 5,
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
            "rain_chance_pct": daily.get("precipitation_probability_max", [None] * 10)[i],
            "sunrise": (daily.get("sunrise") or [None] * 10)[i],
            "sunset": (daily.get("sunset") or [None] * 10)[i],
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
        lines += ["", f"**Next {len(w['days'])} days:**"]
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


# ------------------------------------------------------------ road news
ROAD_WORDS = (
    "road", "roads", "rasta", "rastay", "kkh", "karakoram highway",
    "karakoram", "highway", "closure", "closed", "band hai", "band hain",
    "rasta band", "road band", "landslide", "blocked", "blockage",
    "traffic", "road condition", "road conditions", "road update",
    "road updates", "latest news", "news update", "taza khabar",
    "khabar", "sarak", "sadak",
)


def is_road_question(question: str) -> bool:
    """Road/news intent, English + Roman Urdu, word-boundary matched."""
    q = question.lower()
    if re.search(r"\bnews\b", q) and re.search(
            r"\b(road|kkh|karakoram|skardu|gilgit|hunza|travel|trip)\b", q):
        return True
    if detect_road(question):
        return True
    return any(re.search(rf"\b{re.escape(w)}\b", q) for w in ROAD_WORDS)


# Specific roads a user can ask about. When one is named, the news
# search is targeted at that road only and headlines are filtered to
# titles that actually mention it (or an alias) — other roads' news is
# never substituted. `detect` = phrases in the question, `aliases` =
# regexes a headline title must match, `query` = Google News terms.
ROADS: dict[str, dict] = {
    "kkh": {
        "name": "Karakoram Highway (KKH)",
        "detect": (r"\bkkh\b", r"\bkarakoram\s+highway\b",
                   r"\bkarakoram\b"),
        "aliases": (r"\bkkh\b", r"\bkarakoram\s+highway\b",
                    r"\bkarakoram\b"),
        "query": '"Karakoram Highway" OR KKH',
    },
    "skardu_road": {
        "name": "Gilgit–Skardu Road",
        "detect": (r"\bgilgit[\s\-–—]+skardu\s+(?:road|highway)\b",
                   r"\bskardu\s+(?:road|highway)\b",
                   r"\broad\s+to\s+skardu\b"),
        "aliases": (r"\bgilgit[\s\-–—]+skardu\b",
                    r"\bskardu\s+(?:road|highway)\b",
                    r"\broad\s+to\s+skardu\b"),
        "query": ('"Gilgit-Skardu Road" OR "Gilgit Skardu road" '
                  'OR "Skardu road"'),
    },
    "chitral_gilgit": {
        "name": "Chitral–Gilgit Road",
        "detect": (r"\bchitral[\s\-–—]+gilgit\s+(?:road|highway)\b",
                   r"\bshandur\s+(?:road|pass)\b"),
        "aliases": (r"\bchitral[\s\-–—]+gilgit\b",
                    r"\bshandur\b"),
        "query": ('"Chitral-Gilgit road" OR "Chitral Gilgit road" '
                  'OR "Shandur road" OR "Shandur Pass"'),
    },
    "babusar": {
        "name": "Babusar Pass Road",
        "detect": (r"\bbabusar\s+(?:road|pass|top)\b", r"\bbabusar\b"),
        "aliases": (r"\bbabusar\b",),
        "query": '"Babusar Pass" OR "Babusar road" OR "Babusar Top"',
    },
    "khunjerab": {
        "name": "Khunjerab Pass Road",
        "detect": (r"\bkhunjerab\s+(?:road|pass)\b",),
        "aliases": (r"\bkhunjerab\b",),
        "query": '"Khunjerab Pass" OR "Khunjerab road"',
    },
    "deosai": {
        "name": "Deosai Road",
        "detect": (r"\bdeosai\s+(?:road|pass)\b",),
        "aliases": (r"\bdeosai\b",),
        "query": '"Deosai road" OR "Deosai Pass"',
    },
    "astore": {
        "name": "Astore Road",
        "detect": (r"\bastore\s+(?:road|highway)\b",
                   r"\broad\s+to\s+astore\b"),
        "aliases": (r"\bastore\s+(?:road|highway)\b",
                    r"\broad\s+to\s+astore\b"),
        "query": '"Astore road" OR "road to Astore"',
    },
    "ghizer": {
        "name": "Ghizer Road",
        "detect": (r"\bghizer\s+(?:road|highway)\b",
                   r"\broad\s+to\s+ghizer\b"),
        "aliases": (r"\bghizer\s+(?:road|highway)\b",
                    r"\broad\s+to\s+ghizer\b"),
        "query": '"Ghizer road" OR "road to Ghizer"',
    },
    "hunza_road": {
        "name": "Hunza Road",
        "detect": (r"\bhunza\s+(?:road|highway)\b",
                   r"\broad\s+to\s+hunza\b"),
        "aliases": (r"\bhunza\s+(?:road|highway)\b",
                    r"\broad\s+to\s+hunza\b",
                    r"\battabad\b"),
        "query": '"Hunza road" OR "road to Hunza" OR Attabad',
    },
    "khaplu_road": {
        "name": "Khaplu Road",
        "detect": (r"\bkhaplu\s+(?:road|highway)\b",
                   r"\broad\s+to\s+khaplu\b"),
        "aliases": (r"\bkhaplu\s+(?:road|highway)\b",
                    r"\broad\s+to\s+khaplu\b"),
        "query": '"Khaplu road" OR "road to Khaplu"',
    },
    "shigar_road": {
        "name": "Shigar Road",
        "detect": (r"\bshigar\s+(?:road|highway)\b",
                   r"\broad\s+to\s+shigar\b"),
        "aliases": (r"\bshigar\s+(?:road|highway)\b",
                    r"\broad\s+to\s+shigar\b"),
        "query": '"Shigar road" OR "road to Shigar"',
    },
    "naltar_road": {
        "name": "Naltar Road",
        "detect": (r"\bnaltar\s+(?:road|highway)\b",
                   r"\broad\s+to\s+naltar\b"),
        "aliases": (r"\bnaltar\s+(?:road|highway)\b",
                    r"\broad\s+to\s+naltar\b"),
        "query": '"Naltar road" OR "road to Naltar"',
    },
    "fairy_meadows_road": {
        "name": "Fairy Meadows Road",
        "detect": (r"\bfairy\s+meadows\s+(?:road|track)\b",
                   r"\braikot\s+(?:road|bridge)\b"),
        "aliases": (r"\bfairy\s+meadows\b", r"\braikot\b"),
        "query": '"Fairy Meadows road" OR "Raikot bridge"',
    },
}


def detect_road(question: str) -> str | None:
    """Key of the specific road named in the question, else None.

    Earliest mention wins when several roads are named. A generic
    "<Place> road" for a known place also counts as specific.
    """
    q = question.lower()
    best: tuple[int, str] | None = None
    for key, road in ROADS.items():
        for pattern in road["detect"]:
            m = re.search(pattern, q)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), key)
    if best:
        return best[1]
    for name in sorted(PLACES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(name.lower())}\s+"
                     rf"(?:road|highway)\b", q):
            return f"place:{name}"
    return None


def _road_info(road_key: str | None) -> dict | None:
    """Road spec for a key from detect_road(), incl. dynamic places."""
    if not road_key:
        return None
    if road_key in ROADS:
        return {"key": road_key, **ROADS[road_key]}
    if road_key.startswith("place:"):
        name = road_key.split(":", 1)[1]
        low = re.escape(name.lower())
        return {
            "key": road_key,
            "name": f"{name} Road",
            "aliases": (rf"\b{low}\s+(?:road|highway)\b",
                        rf"\broad\s+to\s+{low}\b"),
            "query": f'"{name} road" OR "road to {name}"',
        }
    return None


def _headline_matches_road(title: str, road: dict) -> bool:
    t = title.lower()
    return any(re.search(p, t) for p in road["aliases"])


_ROAD_TERMS = ("(road OR closure OR closed OR reopened OR landslide OR "
               "blocked OR blockage OR traffic OR snowfall OR restoration)")


def _news_query(place: str | None, road: dict | None = None) -> str:
    if road:
        return f'({road["query"]}) {_ROAD_TERMS} when:14d'
    area = f'"{place}" OR ' if place else ""
    return (f'({area}"Gilgit-Baltistan" OR Skardu OR Gilgit OR '
            f'"Karakoram Highway" OR KKH) '
            f'(road OR closure OR closed OR landslide OR blocked OR traffic) '
            f'when:14d')


def _parse_rss_date(raw: str | None) -> str | None:
    if not raw:
        return None
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(PKT).strftime("%d %b %Y, %I:%M %p PKT")
    except Exception:
        return raw


def _fetch_google_news(place: str | None, limit: int,
                       road: dict | None = None) -> list[dict]:
    try:
        r = requests.get(
            GOOGLE_NEWS_RSS,
            params={"q": _news_query(place, road), "hl": "en-PK",
                    "gl": "PK", "ceid": "PK:en"},
            headers=NEWS_HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception:
        return []
    items, seen = [], set()
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        source = re.sub(r"\s+", " ", item.findtext("source") or "").strip()
        # Google appends " - Source" to titles; drop that duplicate.
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3].strip()
        key = re.sub(r"\W+", " ", title.lower()).strip()
        if not title or not link or key in seen:
            continue
        seen.add(key)
        items.append({
            "title": title,
            "link": link,
            "source": source or "Google News",
            "published": _parse_rss_date(item.findtext("pubDate")),
        })
        if len(items) >= limit:
            break
    return items


def _fetch_gdelt_news(place: str | None, limit: int,
                      road: dict | None = None) -> list[dict]:
    if road:
        query = f'({road["query"]}) (road OR closure OR landslide)'
    else:
        area = f'"{place}" OR ' if place else ""
        query = (f'({area}"Gilgit-Baltistan" OR "Karakoram Highway" '
                 f'OR Skardu) (road OR closure OR landslide)')
    try:
        r = requests.get(GDELT_URL, params={
            "query": query, "mode": "ArtList", "maxrecords": limit,
            "format": "json", "timespan": "14d", "sort": "datedesc",
        }, headers=NEWS_HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        articles = r.json().get("articles", [])
    except Exception:
        return []
    items = []
    for a in articles[:limit]:
        seen = a.get("seendate") or ""
        try:
            published = datetime.strptime(
                seen, "%Y%m%dT%H%M%SZ").replace(
                tzinfo=timezone.utc).astimezone(PKT).strftime(
                "%d %b %Y, %I:%M %p PKT")
        except Exception:
            published = seen or None
        if a.get("title") and a.get("url"):
            items.append({
                "title": a["title"].strip(),
                "link": a["url"],
                "source": a.get("domain") or "GDELT",
                "published": published,
            })
    return items


def _published_dt(item: dict) -> datetime:
    """Parse the formatted PKT date back for newest-first sorting."""
    try:
        return datetime.strptime(
            item.get("published") or "", "%d %b %Y, %I:%M %p PKT")
    except (ValueError, TypeError):
        return datetime.min


def fetch_road_news(place: str | None = None, limit: int = 3,
                    road_key: str | None = None) -> dict | None:
    """Recent road headlines (free, no key), newest first, max `limit`.

    With `road_key` (from detect_road) the search is targeted at that
    one road and only headlines whose title mentions the road/alias
    are kept; if none match, a dict with empty `items` is returned so
    the caller can say "no recent news for this road" instead of
    showing another road's headlines. Without it, GB-wide headlines.

    Google News RSS first, GDELT fallback. Returns None only for the
    general search when both fail / nothing is found.
    """
    road = _road_info(road_key)
    # A bigger pool for a specific road: filtering by title drops most
    # candidates, so fetch plenty before keeping the newest matches.
    pool = 30 if road else max(limit * 3, 10)
    items = _fetch_google_news(place, pool, road)
    provider = "Google News"
    if road:
        items = [i for i in items
                 if _headline_matches_road(i["title"], road)]
    if not items:
        gdelt = _fetch_gdelt_news(place, pool, road)
        if road:
            gdelt = [i for i in gdelt
                     if _headline_matches_road(i["title"], road)]
        if gdelt:
            items, provider = gdelt, "GDELT"
    if not items and not road:
        return None
    items = sorted(items, key=_published_dt, reverse=True)[:limit]
    return {
        "place": place,
        "road": road["name"] if road else None,
        "road_key": road_key,
        "items": items,
        "provider": provider,
        "fetched_at": datetime.now(PKT).strftime("%d %b %Y, %I:%M %p PKT"),
    }


# Theme words scanned in headline titles only — the summary below is
# derived strictly from what the headlines themselves say, attributed
# as reporting, never stated as an official open/closed status.
_ROAD_THEMES = (
    (("reopens", "reopened", "restoration", "restored", "resumes",
      "resumed"), "reopening/restoration"),
    (("landslide", "landslides"), "landslides"),
    (("snowfall", "snow", "blizzard"), "snowfall"),
    (("blocked", "blockage", "closed", "closure", "severing",
      "cut off", "disrupts", "disrupted", "cripples"), "road disruption"),
    (("rain", "flood", "flooding"), "rain/flooding"),
    (("accident", "kills", "killed", "dead"), "a fatal incident"),
    (("construction", "repair", "maintenance"), "road construction work"),
    (("traffic", "congestion"), "traffic problems"),
)


def _road_summary(items: list[dict], road_name: str | None = None) -> str:
    """One-line summary from headline themes only, no invented status.

    Scoped to the named road when the question was about one road.
    """
    titles = " ".join(i["title"].lower() for i in items)
    found = [label for words, label in _ROAD_THEMES
             if any(re.search(rf"\b{re.escape(w)}\b", titles)
                    for w in words)]
    scope = f"the {road_name}" if road_name else "roads in Gilgit-Baltistan"
    if not found:
        return (f"Latest headlines on {scope} are below — "
                "they do not state a clear official status.")
    themes = found[0] if len(found) == 1 else (
        ", ".join(found[:-1]) + f" and {found[-1]}")
    return f"Latest headlines report {themes} affecting {scope}."


def road_news_markdown(news: dict) -> str:
    """Short road answer: 1-line summary, top 3 headlines, disclaimer.

    For a specific road with no matching recent headline, says so
    plainly — other roads' headlines are never substituted.
    """
    road_name = news.get("road")
    items = sorted(news["items"], key=_published_dt, reverse=True)[:3]
    if road_name and not items:
        return (
            f"**No recent news found for the {road_name} "
            f"in the last 14 days.**\n\n"
            "_That does not confirm the road is open or closed — "
            "confirm with GBDMA / FWO before travelling._")
    lines = [f"**{_road_summary(items, road_name)}**", ""]
    for item in items:
        # Plain text only (Syed: no links) — headline as a text point
        # with source and date, no URL.
        date = f", {item['published']}" if item.get("published") else ""
        lines.append(f"- {item['title']} — {item['source']}{date}")
    lines += [
        "",
        "_News headlines only, not official status — confirm with "
        "GBDMA / FWO before travelling._",
    ]
    return "\n".join(lines)
