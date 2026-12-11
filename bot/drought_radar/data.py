"""Free, keyless data sources for one farm location.

- Soil moisture: ERA5-Land reanalysis through the Open-Meteo archive API (no key).
- Vegetation (NDVI) and plant water (NDMI): Sentinel-2 L2A through Microsoft
  Planetary Computer's public STAC + data APIs (no key for these endpoints).

Everything uses the Python standard library only, so the bot runs anywhere.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

OPEN_METEO_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
PC_STAC_SEARCH = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
PC_ITEM_STATS = "https://planetarycomputer.microsoft.com/api/data/v1/item/statistics"
USER_AGENT = "drought-radar/0.1 (+open source)"
TIMEOUT = 40


@dataclass
class FarmReading:
    """Everything the alert rules need for one farm."""

    lat: float
    lon: float
    soil_monthly: list[tuple[str, float]] = field(default_factory=list)  # (YYYY-MM, m3/m3) topsoil 0-7 cm
    deep_monthly: list[tuple[str, float]] = field(default_factory=list)  # (YYYY-MM, m3/m3) 28-100 cm
    soil_now: float | None = None  # mean of the last 7 available days, topsoil
    scenes: list[dict] = field(default_factory=list)  # [{"date": "YYYY-MM-DD", "ndvi": x, "ndmi": y}] newest first
    errors: list[str] = field(default_factory=list)


def _get_json(url: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode())


# ---------- soil moisture (Open-Meteo / ERA5-Land) ----------

def soil_moisture(lat: float, lon: float, today: dt.date | None = None) -> tuple[list, list, float | None]:
    """Monthly means for the last 12 months plus a 'now' value.

    ERA5-Land arrives with a delay of about five days, so 'now' is the mean of
    the last seven days that exist.
    """
    today = today or dt.date.today()
    end = today - dt.timedelta(days=6)
    start = (end.replace(day=1) - dt.timedelta(days=330)).replace(day=1)
    q = urllib.parse.urlencode({
        "latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}",
        "start_date": start.isoformat(), "end_date": end.isoformat(),
        "hourly": "soil_moisture_0_to_7cm,soil_moisture_28_to_100cm",
        "timezone": "GMT",
    })
    js = _get_json(f"{OPEN_METEO_ARCHIVE}?{q}")
    return summarize_soil(js["hourly"])


def summarize_soil(hourly: dict) -> tuple[list, list, float | None]:
    times = hourly["time"]
    top = hourly["soil_moisture_0_to_7cm"]
    deep = hourly["soil_moisture_28_to_100cm"]
    months_top: dict[str, list[float]] = {}
    months_deep: dict[str, list[float]] = {}
    valid_top: list[float] = []
    for t, a, b in zip(times, top, deep):
        m = t[:7]
        if a is not None:
            months_top.setdefault(m, []).append(a)
            valid_top.append(a)
        if b is not None:
            months_deep.setdefault(m, []).append(b)
    mean = lambda xs: sum(xs) / len(xs)
    soil_monthly = [(m, round(mean(v), 4)) for m, v in sorted(months_top.items())]
    deep_monthly = [(m, round(mean(v), 4)) for m, v in sorted(months_deep.items())]
    now = round(mean(valid_top[-24 * 7:]), 4) if valid_top else None
    return soil_monthly, deep_monthly, now


# ---------- vegetation (Sentinel-2 via Planetary Computer) ----------

def field_polygon(lat: float, lon: float, radius_m: float = 150) -> dict:
    """A small square around the pin, roughly one center-pivot field."""
    dlat = radius_m / 111_320
    dlon = radius_m / (111_320 * max(math.cos(math.radians(lat)), 0.2))
    ring = [[lon - dlon, lat - dlat], [lon + dlon, lat - dlat], [lon + dlon, lat + dlat],
            [lon - dlon, lat + dlat], [lon - dlon, lat - dlat]]
    return {"type": "Polygon", "coordinates": [ring]}


def find_scenes(lat: float, lon: float, days: int = 75, max_cloud: int = 20, limit: int = 8) -> list[dict]:
    end = dt.datetime.utcnow()
    start = end - dt.timedelta(days=days)
    body = {
        "collections": ["sentinel-2-l2a"],
        "intersects": {"type": "Point", "coordinates": [lon, lat]},
        "datetime": f"{start:%Y-%m-%dT00:00:00Z}/{end:%Y-%m-%dT23:59:59Z}",
        "query": {"eo:cloud_cover": {"lt": max_cloud}},
        "sortby": [{"field": "datetime", "direction": "desc"}],
        "limit": limit,
    }
    return _get_json(PC_STAC_SEARCH, body).get("features", [])


def _first_mean(obj):
    """Planetary Computer's statistics answer nests the band stats; find the first 'mean'."""
    if isinstance(obj, dict):
        if "mean" in obj and isinstance(obj["mean"], (int, float)):
            return float(obj["mean"])
        for v in obj.values():
            m = _first_mean(v)
            if m is not None:
                return m
    elif isinstance(obj, list):
        for v in obj:
            m = _first_mean(v)
            if m is not None:
                return m
    return None


def index_mean(item_id: str, geom: dict, a: str, b: str) -> float | None:
    """Mean of (a-b)/(a+b) over the field. Tries the two expression styles titiler accepts."""
    feature = {"type": "Feature", "properties": {}, "geometry": geom}
    variants = [
        {"assets": [a, b], "asset_as_band": "true", "expression": f"({a}-{b})/({a}+{b})"},
        {"assets": [a, b], "expression": f"({a}_b1-{b}_b1)/({a}_b1+{b}_b1)"},
    ]
    for v in variants:
        params = [("collection", "sentinel-2-l2a"), ("item", item_id)]
        params += [("assets", x) for x in v["assets"]]
        params += [(k, v[k]) for k in v if k != "assets"]
        url = f"{PC_ITEM_STATS}?{urllib.parse.urlencode(params)}"
        try:
            m = _first_mean(_get_json(url, feature))
            if m is not None and -1.0 <= m <= 1.0:
                return round(m, 3)
        except Exception:
            continue
    return None


def vegetation(lat: float, lon: float, max_scenes: int = 4) -> list[dict]:
    geom = field_polygon(lat, lon)
    out = []
    for f in find_scenes(lat, lon)[:max_scenes]:
        ndvi = index_mean(f["id"], geom, "B08", "B04")
        if ndvi is None:
            continue
        ndmi = index_mean(f["id"], geom, "B08", "B11")
        out.append({"date": f["properties"]["datetime"][:10], "ndvi": ndvi, "ndmi": ndmi})
    return out


def read_farm(lat: float, lon: float) -> FarmReading:
    r = FarmReading(lat=lat, lon=lon)
    try:
        r.soil_monthly, r.deep_monthly, r.soil_now = soil_moisture(lat, lon)
    except Exception as e:  # network or API change: report, never crash the bot
        r.errors.append(f"soil: {e}")
    try:
        r.scenes = vegetation(lat, lon)
    except Exception as e:
        r.errors.append(f"vegetation: {e}")
    return r
