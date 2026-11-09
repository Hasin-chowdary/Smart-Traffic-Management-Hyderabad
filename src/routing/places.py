"""Hyderabad place lookup, so routes can be asked for by name.

Two layers: a built-in table of localities (instant, offline, no key), and an
OpenStreetMap geocoding fallback for anything not in it, cached to disk so a
given name is fetched at most once.

This has nothing to do with the forecasting models. It is a lookup table --
a place missing here means it was never typed into the dict, not that anything
needs training.
"""
from __future__ import annotations

import json
import re

from src.config import data_path

PLACES: dict[str, tuple[float, float]] = {
    "hitec city": (17.4435, 78.3772),
    "hitech city": (17.4435, 78.3772),
    "madhapur": (17.4483, 78.3915),
    "gachibowli": (17.4401, 78.3489),
    "kondapur": (17.4615, 78.3620),
    "miyapur": (17.4967, 78.3577),
    "kukatpally": (17.4849, 78.4138),
    "financial district": (17.4156, 78.3410),
    "jubilee hills": (17.4310, 78.4070),
    "banjara hills": (17.4126, 78.4382),
    "ameerpet": (17.4374, 78.4487),
    "begumpet": (17.4400, 78.4665),
    "secunderabad": (17.4399, 78.4983),
    "tarnaka": (17.4239, 78.5245),
    "uppal": (17.4056, 78.5590),
    "dilsukhnagar": (17.3687, 78.5247),
    "lb nagar": (17.3457, 78.5522),
    "charminar": (17.3616, 78.4747),
    "koti": (17.3850, 78.4867),
    "abids": (17.3890, 78.4760),
    "nampally": (17.3841, 78.4666),
    "mehdipatnam": (17.3947, 78.4394),
    "gachibowli stadium": (17.4310, 78.3450),
    "airport": (17.2403, 78.4294),
    "shamshabad": (17.2403, 78.4294),
    "rgia": (17.2403, 78.4294),
    "kompally": (17.5416, 78.4863),
    "patancheru": (17.5300, 78.2650),
    "manikonda": (17.4045, 78.3840),
    "attapur": (17.3612, 78.4260),
    # North-west corridor
    "bachupally": (17.5460, 78.3870),
    "nizampet": (17.5090, 78.3890),
    "pragathi nagar": (17.5230, 78.3960),
    "bollaram": (17.5390, 78.3560),
    "dundigal": (17.5920, 78.4200),
    "gajularamaram": (17.5220, 78.4310),
    "jeedimetla": (17.5040, 78.4470),
    "suchitra": (17.5120, 78.4680),
    "medchal": (17.6290, 78.4810),
    # West
    "tellapur": (17.4870, 78.2860),
    "gopanpally": (17.4560, 78.3220),
    "nallagandla": (17.4700, 78.3130),
    "chandanagar": (17.4930, 78.3230),
    "lingampally": (17.4930, 78.3170),
    "narsingi": (17.3910, 78.3390),
    "kokapet": (17.4090, 78.3300),
    "nanakramguda": (17.4230, 78.3450),
    "raidurg": (17.4310, 78.3760),
    # Central
    "panjagutta": (17.4270, 78.4520),
    "somajiguda": (17.4230, 78.4590),
    "sr nagar": (17.4420, 78.4430),
    "erragadda": (17.4520, 78.4360),
    "moosapet": (17.4670, 78.4270),
    "lakdikapul": (17.4020, 78.4600),
    "masab tank": (17.3990, 78.4470),
    "toli chowki": (17.3960, 78.4130),
    "shaikpet": (17.4090, 78.4020),
    "film nagar": (17.4130, 78.4130),
    "golconda": (17.3833, 78.4011),
    # East / north-east
    "malkajgiri": (17.4470, 78.5290),
    "nacharam": (17.4270, 78.5560),
    "habsiguda": (17.4060, 78.5460),
    "ramanthapur": (17.3930, 78.5390),
    "ecil": (17.4750, 78.5720),
    "sainikpuri": (17.4930, 78.5490),
    "alwal": (17.5030, 78.5080),
    "bowenpally": (17.4700, 78.4780),
    "trimulgherry": (17.4660, 78.5030),
    "ghatkesar": (17.4500, 78.6830),
    "pocharam": (17.4370, 78.6280),
    # South / south-east
    "malakpet": (17.3740, 78.5030),
    "kachiguda": (17.3830, 78.4930),
    "saroornagar": (17.3520, 78.5340),
    "vanasthalipuram": (17.3350, 78.5610),
    "hayathnagar": (17.3270, 78.6010),
    "karmanghat": (17.3400, 78.5220),
    "santoshnagar": (17.3520, 78.5060),
    "chandrayangutta": (17.3350, 78.4890),
    "rajendranagar": (17.3220, 78.4030),
    "adibatla": (17.2260, 78.5560),
}

# Where the OSM fallback caches its answers.
_CACHE = data_path("cache", "geocode.json")
# Hyderabad metro, so a lookup cannot wander to a same-named place elsewhere.
_VIEWBOX = "78.00,17.85,79.00,17.00"


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.strip().lower())


# Leading unit designators. Geocoders match on buildings and streets, not on
# which flat you live in, and leaving these in measurably degrades the result:
# "Armani Sai Vihar" scores 0.7, "Flat 53, Armani Sai Vihar" scores 0.3.
_UNIT_PREFIX = re.compile(
    r"^\s*(?:flat|apt|apartment|door|d\.?\s*no|h\.?\s*no|house|plot|villa|"
    r"block|room|shop|unit|#)\s*\.?\s*[-#]?\s*"
    # House numbers here are often hyphenated: "8-2-120", "1/4", "12A".
    r"(?:[0-9]+[a-z]?(?:[-/][0-9]+[a-z]?)*)?[\s,./-]+",
    re.IGNORECASE)


def strip_unit(text: str) -> str:
    """Remove a leading flat/door/plot number, keeping the building name."""
    out, prev = text.strip(), None
    while out != prev:            # "Flat 53, Block B, X" needs two passes
        prev = out
        out = _UNIT_PREFIX.sub("", out).strip(" ,.-/")
    return out or text.strip()


def geocode_tomtom(query: str, limit: int = 5, timeout: float = 8.0) -> list[dict]:
    """Search TomTom for a place. Returns candidates, best first.

    TomTom's POI database covers Indian apartment complexes and gated
    communities that OpenStreetMap simply does not have -- "Praneeth Pranav
    Homes" returns nothing from Nominatim and an exact match from TomTom.

    NOTE: these calls come out of the SAME daily quota as traffic collection.
    Results are cached on disk so a given query costs one request, ever.
    """
    from src.config import CONFIG, tomtom_api_key

    cleaned = strip_unit(query)
    key = "tt:" + _norm(cleaned)
    cache = _load_cache()
    if key in cache:
        return cache[key] or []

    north, south, east, west = CONFIG["city"]["areas"]["hmda"]
    try:
        import httpx
        from urllib.parse import quote
        r = httpx.get(
            f"https://api.tomtom.com/search/2/search/{quote(cleaned)}.json",
            params={"key": tomtom_api_key(), "limit": limit, "countrySet": "IN",
                    "lat": (north + south) / 2, "lon": (east + west) / 2,
                    "radius": 60000},
            timeout=timeout)
        r.raise_for_status()
        results = r.json().get("results", [])
    except Exception:
        return []

    out = []
    for d in results:
        pos = d.get("position") or {}
        if "lat" not in pos or "lon" not in pos:
            continue
        name = (d.get("poi", {}).get("name")
                or d.get("address", {}).get("freeformAddress", "").split(",")[0])
        out.append({
            "name": name or cleaned,
            "address": d.get("address", {}).get("freeformAddress", ""),
            "lat": float(pos["lat"]), "lon": float(pos["lon"]),
            "score": round(float(d.get("score", 0)), 2),
            "kind": d.get("type", ""),
        })

    cache[key] = out
    _save_cache(cache)
    return out


def _load_cache() -> dict:
    if _CACHE.exists():
        try:
            return json.loads(_CACHE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def _save_cache(cache: dict) -> None:
    _CACHE.write_text(json.dumps(cache, indent=1), encoding="utf-8")


def geocode_osm(query: str, timeout: float = 8.0) -> tuple[float, float] | None:
    """Look a name up on OpenStreetMap, bounded to Hyderabad and cached.

    Cached on disk so repeated lookups cost nothing and Nominatim's usage
    policy is respected. Returns None on any failure -- geocoding is a
    convenience, and losing it must not break routing.
    """
    key = _norm(query)
    cache = _load_cache()
    if key in cache:
        hit = cache[key]
        return tuple(hit) if hit else None

    try:
        import httpx
        r = httpx.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": f"{query}, Hyderabad, Telangana, India", "format": "json",
                    "limit": 1, "viewbox": _VIEWBOX, "bounded": 1},
            headers={"User-Agent": "smart-traffic-hyderabad/1.0 (student project)"},
            timeout=timeout,
        )
        r.raise_for_status()
        data = r.json()
        found = (float(data[0]["lat"]), float(data[0]["lon"])) if data else None
    except Exception:
        return None

    cache[key] = list(found) if found else None
    _save_cache(cache)
    return found


def resolve(text: str, use_osm: bool = True) -> tuple[float, float]:
    """Accept 'lat,lon' or a place name. Raises ValueError with suggestions."""
    raw = text.strip()

    if "," in raw:
        try:
            lat, lon = (float(p) for p in raw.split(",", 1))
            return lat, lon
        except ValueError:
            pass   # not coordinates; fall through to name lookup

    key = _norm(raw)
    if key in PLACES:
        return PLACES[key]

    hits = [name for name in PLACES if key and key in name]
    if len(hits) == 1:
        return PLACES[hits[0]]
    if hits:
        raise ValueError(f"{raw!r} is ambiguous: {', '.join(sorted(hits)[:6])}")

    # TomTom first: its POI data covers apartment complexes and gated
    # communities that OpenStreetMap does not carry at all.
    hits = geocode_tomtom(raw)
    if hits:
        return hits[0]["lat"], hits[0]["lon"]

    if use_osm and key:
        found = geocode_osm(raw)
        if found:
            return found

    raise ValueError(
        f"Could not find {raw!r} in Hyderabad. Use 'lat,lon', or click the map.")


def suggest(query: str, limit: int = 6) -> list[dict]:
    """Autocomplete candidates: local gazetteer first, then TomTom."""
    key = _norm(query)
    if not key:
        return []

    out = [{"name": n.title(), "address": "Hyderabad", "lat": PLACES[n][0],
            "lon": PLACES[n][1], "score": 1.0, "kind": "locality"}
           for n in PLACES if key in n][:limit]

    if len(out) < limit:
        seen = {(round(o["lat"], 4), round(o["lon"], 4)) for o in out}
        for hit in geocode_tomtom(query, limit=limit):
            if (round(hit["lat"], 4), round(hit["lon"], 4)) not in seen:
                out.append(hit)
            if len(out) >= limit:
                break
    return out


def names() -> list[str]:
    return sorted(PLACES)
