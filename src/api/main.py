"""Dashboard API.

Everything here is derived state: the collector owns the data, this only reads
it. Reads are cached against the newest poll file's mtime, because rebuilding
the routing graphs on every request would make the map unusable while adding
nothing -- the underlying data only changes when a poll lands.

Run:  python -m uvicorn src.api.main:app --reload --port 8000
"""
from __future__ import annotations

import base64
import glob
import json
import os
import secrets
from pathlib import Path

import geopandas as gpd
import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from src.config import CONFIG, ROOT, data_path
from src.data.current import CONGESTED, SEVERE, latest_segment_speeds, summarise
from src.routing.places import names as place_names
from src.routing.places import resolve, suggest
from src.routing.router import (VEHICLES, build_directions, build_graph,
                                effective_speeds, load_segments, nearest_node,
                                node_coordinates, route, time_of_path)
from src.viz.congestion_map import colour_for

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Hyderabad Traffic Intelligence")

# Optional HTTP Basic auth, enabled only when PORTAL_USER and PORTAL_PASS are
# set. Local development stays open; a public deployment sets them and every
# route, API included, requires credentials.
PORTAL_USER = os.getenv("PORTAL_USER", "")
PORTAL_PASS = os.getenv("PORTAL_PASS", "")


@app.middleware("http")
async def require_auth(request: Request, call_next):
    if PORTAL_USER and PORTAL_PASS:
        header = request.headers.get("authorization", "")
        expected = "Basic " + base64.b64encode(
            f"{PORTAL_USER}:{PORTAL_PASS}".encode()).decode()
        # compare_digest: a plain == leaks the shared prefix length via timing.
        if not (header and secrets.compare_digest(header, expected)):
            return Response(status_code=401, content="Authentication required",
                            headers={"WWW-Authenticate": 'Basic realm="portal"'})
    return await call_next(request)

_cache: dict = {"stamp": None}
TZ = CONFIG["city"]["timezone"]


def to_local(ts) -> str | None:
    """UTC timestamp -> 'YYYY-MM-DD HH:MM IST'.

    The portal is for Hyderabad; showing UTC makes every reader do the
    arithmetic and invites off-by-5.5-hours mistakes.
    """
    if ts is None:
        return None
    t = pd.to_datetime(ts, utc=True, format="ISO8601")
    label = t.tz_convert(TZ)
    return f"{label:%Y-%m-%d %H:%M} {label:%Z}"


def _data_stamp() -> float:
    """Newest poll file mtime — the cache key for everything derived."""
    files = glob.glob(str(ROOT / CONFIG["collection"]["raw_dir"] / "*" / "*.parquet"))
    return max((os.path.getmtime(f) for f in files), default=0.0)


def state() -> dict:
    """Segments, live speeds and routing graphs, rebuilt only when data changes."""
    stamp = _data_stamp()
    if _cache.get("stamp") == stamp:
        return _cache

    segs = load_segments()
    live = latest_segment_speeds()
    gdf = gpd.read_parquet(data_path("network", "segments.parquet"))

    _cache.clear()
    _cache.update(stamp=stamp, segs=segs, live=live, gdf=gdf,
                  coords=node_coordinates(segs), graphs={}, geojson={})
    return _cache


def graphs_for(vehicle: str):
    """Routing graphs per vehicle, built once per vehicle per data refresh."""
    st = state()
    if vehicle not in st["graphs"]:
        segs, live = st["segs"], st["live"]
        st["graphs"][vehicle] = (
            build_graph(segs, effective_speeds(segs, live, "current", vehicle)),
            build_graph(segs, effective_speeds(segs, live, "freeflow", vehicle)),
        )
    return st["graphs"][vehicle]


@app.get("/api/status")
def status() -> dict:
    st = state()
    s = summarise(st["live"])
    polls = sorted(glob.glob(
        str(ROOT / CONFIG["collection"]["raw_dir"] / "*" / "core_*.parquet")))
    ff = data_path("network", "freeflow.parquet")
    now = pd.Timestamp.now(tz="UTC")
    age_min = (int((now - pd.to_datetime(s["as_of"], utc=True, format="ISO8601"))
                   .total_seconds() // 60) if s["as_of"] else None)
    return {
        "as_of": str(s["as_of"]) if s["as_of"] else None,
        "as_of_local": to_local(s["as_of"]),
        "as_of_age_min": age_min,
        "server_time_local": to_local(now),
        "timezone": TZ,
        "segments_live": int(s["with_baseline"]),
        "segments_total": int(len(st["segs"])),
        "congested": s["congested"],
        "severe": s["severe"],
        "closed": s["closed"],
        "median_speed": None if pd.isna(s["median_speed"]) else round(s["median_speed"], 1),
        "core_polls": len(polls),
        "has_baselines": ff.exists() and len(pd.read_parquet(ff)) > 0,
        "thresholds": {"congested": CONGESTED, "severe": SEVERE},
    }


@app.get("/api/congestion")
def congestion(area: str = Query("ghmc"), limit: int = Query(6000, le=20000)):
    if area not in CONFIG["city"]["areas"]:
        raise HTTPException(400, f"unknown area {area!r}")
    st = state()
    key = f"{area}:{limit}"
    if key in st["geojson"]:
        return JSONResponse(json.loads(st["geojson"][key]))

    gdf = st["gdf"].merge(st["live"], on="seg_id", how="inner")
    gdf = gdf[gdf["ratio"].notna()]
    if gdf.empty:
        return JSONResponse({"type": "FeatureCollection", "features": []})

    north, south, east, west = CONFIG["city"]["areas"][area]
    gdf = gdf.cx[west:east, south:north]
    if len(gdf) > limit:
        gdf = gdf.nsmallest(limit, "ratio")   # worst first if truncated

    # ~5 m tolerance: invisible at city zoom, and roughly halves payload size.
    gdf = gdf.copy()
    gdf["geometry"] = gdf.geometry.simplify(0.00005, preserve_topology=False)
    gdf["colour"] = gdf["ratio"].map(colour_for)
    gdf["speed_kmh"] = gdf["speed_kmh"].round(1)
    gdf["free_flow_kmh"] = gdf["free_flow_kmh"].round(1)

    payload = gdf[["geometry", "seg_id", "name", "highway", "speed_kmh",
                   "free_flow_kmh", "ratio", "colour"]].to_json()
    st["geojson"][key] = payload
    return JSONResponse(json.loads(payload))


def _latlon(s: str) -> tuple[float, float]:
    try:
        return resolve(s)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.get("/api/places")
def places() -> dict:
    return {"names": place_names()}


@app.get("/api/geocode")
def api_geocode(q: str = Query(..., min_length=3)) -> dict:
    """Autocomplete for the route boxes.

    Each uncached TomTom lookup spends one request from the same daily quota
    as traffic collection, so results are cached on disk and the client is
    expected to debounce.
    """
    return {"query": q, "results": suggest(q)}


@app.get("/api/vehicles")
def vehicles() -> dict:
    return {"vehicles": [{"id": k, "label": v["label"]} for k, v in VEHICLES.items()]}


@app.get("/api/forecast")
def api_forecast(area: str = Query("ghmc"), horizon: int = Query(60),
                 limit: int = Query(6000, le=20000)):
    """Predicted congestion, coloured on the same scale as /api/congestion.

    Ratio uses the *same* free-flow baseline as the live map, so the two
    layers are directly comparable — a segment turning red between them means
    the model predicts deterioration, not a change of yardstick.
    """
    st = state()
    fc_path = data_path("processed", "forecast_core.parquet")
    if not fc_path.exists():
        return JSONResponse({"type": "FeatureCollection", "features": [],
                             "note": "no forecast; run src.models.predict"})

    col = f"pred_{horizon}min"
    fc = pd.read_parquet(fc_path)
    if col not in fc.columns:
        raise HTTPException(400, f"no {col}; have "
                                 f"{[c for c in fc.columns if c.startswith('pred_')]}")

    ff = st["live"][["seg_id", "free_flow_kmh"]]
    gdf = st["gdf"].merge(fc[["seg_id", col]], on="seg_id", how="inner") \
                   .merge(ff, on="seg_id", how="inner")
    gdf = gdf[gdf["free_flow_kmh"].notna() & (gdf["free_flow_kmh"] > 0)]
    if gdf.empty:
        return JSONResponse({"type": "FeatureCollection", "features": []})

    north, south, east, west = CONFIG["city"]["areas"][area]
    gdf = gdf.cx[west:east, south:north].copy()
    gdf["ratio"] = (gdf[col] / gdf["free_flow_kmh"]).round(3)
    if len(gdf) > limit:
        gdf = gdf.nsmallest(limit, "ratio")

    gdf["geometry"] = gdf.geometry.simplify(0.00005, preserve_topology=False)
    gdf["colour"] = gdf["ratio"].map(colour_for)
    gdf["speed_kmh"] = gdf[col].round(1)
    gdf["free_flow_kmh"] = gdf["free_flow_kmh"].round(1)
    payload = json.loads(
        gdf[["geometry", "seg_id", "name", "highway", "speed_kmh",
             "free_flow_kmh", "ratio", "colour"]].to_json())

    # Say what moment this extends from, so a stale forecast is visible
    # rather than passing as a live one.
    if "anchor_utc" in fc.columns:
        anchor = pd.to_datetime(fc["anchor_utc"].iloc[0], utc=True, format="ISO8601")
        payload["anchor_utc"] = str(fc["anchor_utc"].iloc[0])
        payload["anchor_local"] = to_local(fc["anchor_utc"].iloc[0])
        payload["target_local"] = to_local(anchor + pd.Timedelta(minutes=horizon))
        # Staleness is computed per request, not read from the file. The value
        # stored at prediction time only ages correctly if nobody looks at it
        # later -- which is exactly what a dashboard does.
        payload["stale_min"] = int(
            (pd.Timestamp.now(tz="UTC") - anchor).total_seconds() // 60)
    return JSONResponse(payload)


@app.get("/api/segment")
def segment(seg_id: str = Query(...)) -> dict:
    """Current and predicted conditions for one road segment.

    Backs the click-a-road panel: what it is doing now, and what the model
    expects over the next hour.
    """
    st = state()
    row = st["live"][st["live"]["seg_id"] == seg_id]
    meta = st["gdf"][st["gdf"]["seg_id"] == seg_id]
    if meta.empty:
        raise HTTPException(404, f"unknown segment {seg_id!r}")

    m = meta.iloc[0]
    out = {"seg_id": seg_id, "name": m["name"] or "", "highway": m["highway"],
           "length_m": round(float(m["length_m"])), "series": []}

    free_flow = None
    if not row.empty:
        r = row.iloc[0]
        free_flow = None if pd.isna(r["free_flow_kmh"]) else float(r["free_flow_kmh"])
        out["free_flow_kmh"] = None if free_flow is None else round(free_flow, 1)
        out["series"].append({
            "label": "now", "minutes": 0,
            "speed_kmh": round(float(r["speed_kmh"]), 1),
            "ratio": None if pd.isna(r["ratio"]) else round(float(r["ratio"]), 3),
            "at_local": to_local(r["ts_utc"]),
        })

    path = data_path("processed", "forecast_core.parquet")
    if path.exists():
        fc = pd.read_parquet(path)
        hit = fc[fc["seg_id"] == seg_id]
        if not hit.empty:
            f = hit.iloc[0]
            anchor = (pd.to_datetime(f["anchor_utc"], utc=True, format="ISO8601")
                      if "anchor_utc" in fc.columns else None)
            for col in [c for c in fc.columns if c.startswith("pred_")]:
                mins = int(col[5:-3])
                speed = float(f[col])
                out["series"].append({
                    "label": f"+{mins}m", "minutes": mins,
                    "speed_kmh": round(speed, 1),
                    "ratio": round(speed / free_flow, 3) if free_flow else None,
                    "at_local": to_local(anchor + pd.Timedelta(minutes=mins))
                                if anchor is not None else None,
                })
    return out


@app.get("/api/horizons")
def horizons() -> dict:
    """Which forecast steps exist, so the UI does not hardcode them."""
    path = data_path("processed", "forecast_core.parquet")
    if not path.exists():
        return {"horizons": []}
    cols = [c for c in pd.read_parquet(path).columns if c.startswith("pred_")]
    return {"horizons": sorted(int(c[5:-3]) for c in cols)}


@app.get("/api/hotspots")
def hotspots(area: str = Query("ghmc"), limit: int = Query(12, le=50)) -> dict:
    """Worst-affected named roads right now, worst first.

    Aggregated by road name and weighted by segment length: a 3 km arterial
    crawling matters more than one 200 m link that happens to score lower.
    """
    st = state()
    gdf = st["gdf"].merge(st["live"], on="seg_id", how="inner")
    gdf = gdf[gdf["ratio"].notna() & gdf["name"].notna() & (gdf["name"] != "")]
    if gdf.empty:
        return {"roads": []}

    north, south, east, west = CONFIG["city"]["areas"][area]
    gdf = gdf.cx[west:east, south:north].copy()
    # Everything is length-weighted, including the displayed speeds. Mixing a
    # weighted ratio with median speeds produced rows like "50% (35/35)",
    # where the headline percentage contradicted the numbers beside it.
    gdf["_w"] = gdf["length_m"] * gdf["ratio"]
    gdf["_ws"] = gdf["length_m"] * gdf["speed_kmh"]
    gdf["_wf"] = gdf["length_m"] * gdf["free_flow_kmh"]

    g = gdf.groupby("name").agg(
        length_m=("length_m", "sum"), _w=("_w", "sum"),
        _ws=("_ws", "sum"), _wf=("_wf", "sum"),
        segments=("seg_id", "size")).reset_index()
    g["ratio"] = (g["_w"] / g["length_m"]).round(3)
    g["speed"] = g["_ws"] / g["length_m"]
    g["free_flow"] = g["_wf"] / g["length_m"]

    # Ignore slivers: a single short segment is noise, not a congested road.
    g = g[g["length_m"] >= 500]
    g = g.nsmallest(limit, "ratio")
    return {"roads": [{"name": r["name"], "ratio": float(r["ratio"]),
                       "speed_kmh": round(float(r["speed"]), 1),
                       "free_flow_kmh": round(float(r["free_flow"]), 1),
                       "km": round(float(r["length_m"]) / 1000, 1),
                       "segments": int(r["segments"])}
                      for _, r in g.iterrows()]}


@app.get("/api/route")
def api_route(origin: str = Query(..., alias="from"), dest: str = Query(...),
              vehicle: str = Query("car")):
    if vehicle not in VEHICLES:
        raise HTTPException(400, f"unknown vehicle {vehicle!r}")
    st = state()
    g_now, g_free = graphs_for(vehicle)
    o, d = _latlon(origin), _latlon(dest)
    usable = {n for n in g_now.nodes if g_now.out_degree(n) > 0}
    src = nearest_node(st["coords"], *o, within=usable)
    dst = nearest_node(st["coords"], *d, within=usable)

    r_now = route(g_now, src, dst)
    if r_now is None:
        raise HTTPException(404, "no path between those points")
    r_free = route(g_free, src, dst)

    by_id = st["gdf"].set_index("seg_id")
    coords: list[list[float]] = []
    for sid in r_now["seg_ids"]:
        coords.extend([y, x] for x, y in by_id.loc[sid, "geometry"].coords)

    saving = None
    if r_free and r_free["seg_ids"] != r_now["seg_ids"]:
        alt = time_of_path(g_now, r_free["nodes"])
        if alt is not None:
            saving = round(alt - r_now["seconds"])

    return {
        "coords": coords,
        "km": round(r_now["metres"] / 1000, 2),
        "seconds": round(r_now["seconds"]),
        "seconds_freeflow": round(r_free["seconds"]) if r_free else None,
        "segments": len(r_now["seg_ids"]),
        "reroute_saving_s": saving,
        "vehicle": vehicle,
        "steps": build_directions(g_now, r_now["nodes"], by_id),
        "snapped": {"from": st["coords"][src], "to": st["coords"][dst]},
    }


@app.get("/api/history")
def history(limit: int = Query(120, le=500)):
    """Median speed per poll, over the same population as /api/status.

    Deliberately reads the *conflated per-segment* series rather than the raw
    tile rows. Raw rows include local streets that never appear on the map or
    in the stat tiles, and their median sits ~20 km/h below the arterial
    median -- two numbers on one dashboard, both labelled "median speed",
    disagreeing by 2x.
    """
    path = data_path("processed", "segment_observations.parquet")
    if not path.exists():
        return {"points": [], "note": "run `python -m src.data.aggregate` to build history"}

    d = pd.read_parquet(path, columns=["ts_utc", "speed_kmh"])
    g = (d.groupby("ts_utc")["speed_kmh"]
           .agg(median_speed="median", n="size")
           .reset_index().sort_values("ts_utc").tail(limit))
    return {"points": [{"ts": str(r.ts_utc),
                        "median_speed": round(float(r.median_speed), 1),
                        "n": int(r.n)} for r in g.itertuples()]}


@app.get("/")
def index() -> FileResponse:
    # No caching: the dashboard is edited while the server runs, and a browser
    # holding a stale copy silently hides every change.
    return FileResponse(STATIC / "index.html", headers={
        "Cache-Control": "no-store, no-cache, must-revalidate",
        "Pragma": "no-cache"})


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
