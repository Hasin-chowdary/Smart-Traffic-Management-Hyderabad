"""Route recommendation over live and free-flow travel times.

Note which graph this uses. The ST-GNN works on the *line* graph (segments are
nodes, adjacency means "traffic flows from one into the other"). Routing needs
the opposite: intersections are nodes and segments are weighted edges. Both
come from the same segments.parquet.

Edge weight is travel time, not distance -- the whole point is that the fastest
route changes with traffic.

Run:
  python -m src.routing.router --from 17.4435,78.3772 --to 17.3616,78.4747
"""
from __future__ import annotations

import argparse
from math import atan2, cos, degrees, radians, sin

import networkx as nx
import numpy as np
import pandas as pd
from shapely import wkb

from src.config import data_path
from src.data.current import latest_segment_speeds

# Fallback speeds (km/h) when a segment has neither a live reading nor a
# free-flow baseline. Deliberately conservative for Hyderabad arterials.
CLASS_SPEED = {
    "motorway": 60, "motorway_link": 40, "trunk": 50, "trunk_link": 35,
    "primary": 40, "primary_link": 30, "secondary": 32, "secondary_link": 25,
    "tertiary": 25, "tertiary_link": 20,
}
DEFAULT_SPEED = 22.0
MIN_SPEED = 5.0          # a jam is slow, not stationary; keeps weights finite

# Vehicle profiles.
#
# `jam_relief` is a HEURISTIC, not a measurement: TomTom reports flow for
# general traffic, which in Hyderabad is dominated by cars. Motorcycles filter
# through stopped traffic and recover part of the gap back to free-flow speed.
# 0.5 means a bike regains half the difference between jammed and free-flow.
# Nothing in the collected data validates this number -- it is an assumption,
# and it is the one to revisit if bike ETAs look wrong.
VEHICLES: dict[str, dict] = {
    "car":   {"label": "Car",        "jam_relief": 0.0, "cap": None, "avoid": ()},
    "bike":  {"label": "Motorcycle", "jam_relief": 0.5, "cap": 60.0, "avoid": ()},
    "cycle": {"label": "Bicycle",    "jam_relief": 0.0, "cap": 15.0,
              "avoid": ("motorway", "motorway_link", "trunk", "trunk_link")},
}


def load_segments() -> pd.DataFrame:
    path = data_path("network", "segments.parquet")
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Run `python -m src.data.road_network` first.")
    return pd.read_parquet(path)


def node_coordinates(segs: pd.DataFrame) -> dict[str, tuple[float, float]]:
    """Intersection id -> (lat, lon), taken from segment geometry endpoints."""
    coords: dict[str, tuple[float, float]] = {}
    for geom_b, a, b in zip(segs["geometry"], segs["from_node"], segs["to_node"]):
        line = wkb.loads(bytes(geom_b))
        (x0, y0), (x1, y1) = line.coords[0], line.coords[-1]
        coords.setdefault(a, (y0, x0))
        coords.setdefault(b, (y1, x1))
    return coords


def load_forecast(horizon_min: int = 60) -> pd.DataFrame:
    """Model predictions per segment, or empty if none have been generated."""
    path = data_path("processed", "forecast_core.parquet")
    if not path.exists():
        return pd.DataFrame(columns=["seg_id", "speed_kmh"])
    df = pd.read_parquet(path)
    col = f"pred_{horizon_min}min"
    if col not in df.columns:
        available = [c for c in df.columns if c.startswith("pred_")]
        raise SystemExit(f"no {col} in forecast; have {available}")
    return df[["seg_id", col]].rename(columns={col: "speed_kmh"})


def effective_speeds(segs: pd.DataFrame, live: pd.DataFrame, mode: str,
                     vehicle: str = "car", horizon_min: int = 60) -> pd.Series:
    """Speed per segment under `mode`, with an explicit fallback chain.

    mode="predicted" routes on forecast speeds instead of current ones, which
    is what makes the recommendation predictive: on a 45-minute trip the
    traffic met in the second half is not the traffic measured at departure.
    Segments the model has no prediction for fall back to live readings.
    """
    prof = VEHICLES.get(vehicle, VEHICLES["car"])
    idx = segs["seg_id"]
    base = segs["highway"].map(CLASS_SPEED).fillna(DEFAULT_SPEED)

    if mode == "predicted":
        fc = load_forecast(horizon_min)
        if fc.empty:
            raise SystemExit(
                "No forecast found. Run `python -m src.models.predict --model lstm`.")
        pred = fc.set_index("seg_id")["speed_kmh"].reindex(idx).to_numpy()
        # Fall back through live -> free-flow -> class default.
        if live.empty:
            fallback = base.to_numpy(dtype=float)
        else:
            lv = live.set_index("seg_id")
            cur = lv["speed_kmh"].reindex(idx).to_numpy()
            ff = lv["free_flow_kmh"].reindex(idx).to_numpy()
            fallback = np.where(np.isfinite(cur), cur,
                                np.where(np.isfinite(ff), ff, base))
        speed = np.where(np.isfinite(pred) & (pred > 0), pred, fallback)

    elif mode == "freeflow" or live.empty:
        if live.empty:
            speed = base.to_numpy(dtype=float)
        else:
            ff = live.set_index("seg_id")["free_flow_kmh"].reindex(idx).to_numpy()
            speed = np.where(np.isfinite(ff), ff, base)
    else:
        lv = live.set_index("seg_id")
        cur = lv["speed_kmh"].reindex(idx).to_numpy()
        ff = lv["free_flow_kmh"].reindex(idx).to_numpy()
        closed = lv["road_closure"].reindex(idx).fillna(False).to_numpy().astype(bool)

        speed = np.where(np.isfinite(cur), cur, np.where(np.isfinite(ff), ff, base))
        # Motorcycles recover part of the loss to congestion (see VEHICLES).
        if prof["jam_relief"] > 0:
            free = np.where(np.isfinite(ff), ff, base)
            gap = np.clip(free - speed, 0, None)
            speed = speed + gap * prof["jam_relief"]
        speed = np.where(closed, MIN_SPEED, speed)

    if prof["cap"]:
        speed = np.minimum(speed, prof["cap"])
    # Roads this vehicle may not use are made prohibitively slow rather than
    # removed, so a destination on a banned road stays reachable.
    if prof["avoid"]:
        banned = segs["highway"].isin(prof["avoid"]).to_numpy()
        speed = np.where(banned, MIN_SPEED / 10, speed)
    return pd.Series(speed, index=segs.index)


def build_graph(segs: pd.DataFrame, speeds: pd.Series) -> nx.DiGraph:
    G = nx.DiGraph()
    kmh = np.clip(speeds.to_numpy(dtype=float), MIN_SPEED, None)
    seconds = segs["length_m"].to_numpy(dtype=float) * 3.6 / kmh

    for sid, u, v, oneway, length, secs, name, hw in zip(
            segs["seg_id"], segs["from_node"], segs["to_node"],
            segs["oneway"], segs["length_m"], seconds,
            segs["name"], segs["highway"]):
        G.add_edge(u, v, seg_id=sid, length_m=float(length), seconds=float(secs),
                   name=name or "", highway=hw, reversed=False)
        if not oneway:
            # Same geometry, driven the other way -- directions must know, or
            # every turn on a two-way road comes out mirrored.
            G.add_edge(v, u, seg_id=sid, length_m=float(length), seconds=float(secs),
                       name=name or "", highway=hw, reversed=True)
    return G


def compass_bearing(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Bearing in degrees from point a to b, both (lat, lon)."""
    lat1, lon1, lat2, lon2 = map(radians, (a[0], a[1], b[0], b[1]))
    dlon = lon2 - lon1
    x = sin(dlon) * cos(lat2)
    y = cos(lat1) * sin(lat2) - sin(lat1) * cos(lat2) * cos(dlon)
    return (degrees(atan2(x, y)) + 360) % 360


COMPASS = ["north", "north-east", "east", "south-east",
           "south", "south-west", "west", "north-west"]


def _turn(delta: float) -> str:
    """Classify a heading change, in degrees, signed positive for right."""
    a = abs(delta)
    if a < 20:
        return "continue"
    if a >= 165:
        return "make a U-turn"
    side = "right" if delta > 0 else "left"
    if a < 50:
        return f"bear {side}"
    if a < 140:
        return f"turn {side}"
    return f"turn sharp {side}"


def _edge_points(edge: dict, by_id) -> list[tuple[float, float]]:
    """Segment coordinates as (lat, lon), oriented along travel direction."""
    coords = list(by_id.loc[edge["seg_id"], "geometry"].coords)
    pts = [(y, x) for x, y in coords]
    return pts[::-1] if edge["reversed"] else pts


def build_directions(G, nodes: list[str], by_id, min_step_m: float = 40.0) -> list[dict]:
    """Turn-by-turn steps from a node path.

    Consecutive edges on the same road are merged into one instruction, and
    very short steps are folded into the previous one -- otherwise every
    800 m segmentation boundary would read as a separate 'continue'.
    """
    legs = []
    for a, b in zip(nodes[:-1], nodes[1:]):
        e = G[a][b]
        pts = _edge_points(e, by_id)
        if len(pts) < 2:
            continue
        legs.append({
            "name": e["name"] or "",
            "named": bool(e["name"]),
            "metres": e["length_m"], "seconds": e["seconds"],
            "in": compass_bearing(pts[0], pts[1]),
            "out": compass_bearing(pts[-2], pts[-1]),
            "pts": pts,
        })
    if not legs:
        return []

    # Merge runs along the same road. Unnamed stretches merge into whatever
    # precedes them: roughly a quarter of OSM segments here carry no name, and
    # emitting "Continue on unnamed tertiary" for each is noise, not guidance.
    merged = [dict(legs[0])]
    for leg in legs[1:]:
        prev = merged[-1]
        same_road = leg["named"] and leg["name"] == prev["name"]
        absorb_unnamed = not leg["named"] and abs(
            (leg["in"] - prev["out"] + 540) % 360 - 180) < 50
        if same_road or absorb_unnamed:
            prev["metres"] += leg["metres"]
            prev["seconds"] += leg["seconds"]
            prev["out"] = leg["out"]
            prev["pts"] = prev["pts"] + leg["pts"]
        else:
            merged.append(dict(leg))

    steps = []
    for i, leg in enumerate(merged):
        # An unnamed road gets a direction but no invented name.
        where = f" onto {leg['name']}" if leg["named"] else ""
        on = f" on {leg['name']}" if leg["named"] else ""
        if i == 0:
            head = COMPASS[int((leg["in"] + 22.5) % 360 // 45)]
            instruction = f"Head {head}{on}" if leg["named"] else f"Head {head}"
            turn = "start"
        else:
            delta = (leg["in"] - merged[i - 1]["out"] + 540) % 360 - 180
            turn = _turn(delta)
            if turn == "continue":
                instruction = f"Continue{on}" if leg["named"] else "Continue straight"
            else:
                instruction = f"{turn.capitalize()}{where}"
        # Coordinates travel with the step so the map can jump to it, the way
        # tapping an instruction in a navigation app moves the view.
        pts = [[round(y, 6), round(x, 6)] for y, x in leg["pts"]]
        step = {"instruction": instruction, "road": leg["name"], "turn": turn,
                "metres": round(leg["metres"]), "seconds": round(leg["seconds"]),
                "at": pts[0], "coords": pts}

        # Fold negligible steps into the previous instruction.
        if steps and step["metres"] < min_step_m and turn == "continue":
            steps[-1]["metres"] += step["metres"]
            steps[-1]["seconds"] += step["seconds"]
            steps[-1]["coords"] = steps[-1]["coords"] + pts
        else:
            steps.append(step)

    last = steps[-1]["coords"][-1] if steps else [0, 0]
    steps.append({"instruction": "Arrive at destination", "road": "",
                  "turn": "arrive", "metres": 0, "seconds": 0,
                  "at": last, "coords": [last]})
    return steps


def nearest_node(coords: dict[str, tuple[float, float]], lat: float, lon: float,
                 within: set[str] | None = None) -> str:
    """Closest intersection, by equirectangular approximation (fine at city scale)."""
    items = [(k, v) for k, v in coords.items() if within is None or k in within]
    if not items:
        raise ValueError("no candidate nodes")
    keys = [k for k, _ in items]
    pts = np.array([v for _, v in items])
    dlat = np.radians(pts[:, 0] - lat)
    dlon = np.radians(pts[:, 1] - lon) * np.cos(np.radians(lat))
    d = np.hypot(dlat, dlon) * 6371000
    i = int(np.argmin(d))
    return keys[i]


def route(G: nx.DiGraph, src: str, dst: str) -> dict | None:
    try:
        path = nx.shortest_path(G, src, dst, weight="seconds")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None
    seg_ids, seconds, metres = [], 0.0, 0.0
    for a, b in zip(path[:-1], path[1:]):
        e = G[a][b]
        seg_ids.append(e["seg_id"])
        seconds += e["seconds"]
        metres += e["length_m"]
    return {"nodes": path, "seg_ids": seg_ids,
            "seconds": seconds, "metres": metres}


def time_of_path(G: nx.DiGraph, nodes: list[str]) -> float | None:
    """Cost of an existing node path under a different graph's weights."""
    total = 0.0
    for a, b in zip(nodes[:-1], nodes[1:]):
        if not G.has_edge(a, b):
            return None
        total += G[a][b]["seconds"]
    return total


def _fmt(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    return f"{m}m {s:02d}s"


def plan(origin: tuple[float, float], dest: tuple[float, float],
         vehicle: str = "car", forecast: bool = False,
         horizon_min: int = 60) -> dict:
    """Fastest route now, versus free flow, optionally versus the forecast."""
    import geopandas as gpd
    segs = load_segments()
    live = latest_segment_speeds()
    coords = node_coordinates(segs)

    g_now = build_graph(segs, effective_speeds(segs, live, "current", vehicle))
    g_free = build_graph(segs, effective_speeds(segs, live, "freeflow", vehicle))
    g_pred = (build_graph(segs, effective_speeds(segs, live, "predicted",
                                                 vehicle, horizon_min))
              if forecast else None)

    # Snap only to nodes that can actually leave, so we do not start in a sink.
    usable = {n for n in g_now.nodes if g_now.out_degree(n) > 0}
    src = nearest_node(coords, *origin, within=usable)
    dst = nearest_node(coords, *dest, within=usable)

    r_now = route(g_now, src, dst)
    r_free = route(g_free, src, dst)
    if r_now is None:
        return {"ok": False, "reason": "no path between those points",
                "src": src, "dst": dst}

    # Does traffic actually change the recommended route?
    detour_saving = None
    if r_free is not None and r_free["seg_ids"] != r_now["seg_ids"]:
        free_route_now = time_of_path(g_now, r_free["nodes"])
        if free_route_now is not None:
            detour_saving = free_route_now - r_now["seconds"]

    by_id = gpd.read_parquet(data_path("network", "segments.parquet")).set_index("seg_id")
    steps = build_directions(g_now, r_now["nodes"], by_id)

    # What the same trip is forecast to cost, and whether the model would
    # route differently once predicted conditions are taken into account.
    pred = pred_of_now = None
    if g_pred is not None:
        r_pred = route(g_pred, src, dst)
        pred_of_now = time_of_path(g_pred, r_now["nodes"])
        if r_pred is not None:
            pred = {"seconds": r_pred["seconds"], "metres": r_pred["metres"],
                    "reroutes": r_pred["seg_ids"] != r_now["seg_ids"]}

    return {"ok": True, "src": src, "dst": dst, "live_segments": len(live),
            "now": r_now, "free": r_free, "detour_saving": detour_saving,
            "coords": coords, "steps": steps, "vehicle": vehicle,
            "predicted": pred, "now_route_under_forecast": pred_of_now,
            "horizon_min": horizon_min}


def main() -> None:
    from src.routing.places import resolve
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from", dest="origin", required=True,
                    help="place name or lat,lon")
    ap.add_argument("--to", dest="dest", required=True, help="place name or lat,lon")
    ap.add_argument("--vehicle", default="car", choices=list(VEHICLES))
    ap.add_argument("--steps", action="store_true", help="print turn-by-turn directions")
    ap.add_argument("--forecast", action="store_true",
                    help="also route on predicted speeds")
    ap.add_argument("--horizon", type=int, default=60,
                    help="forecast horizon in minutes")
    args = ap.parse_args()

    try:
        origin, dest = resolve(args.origin), resolve(args.dest)
    except ValueError as exc:
        raise SystemExit(str(exc))

    res = plan(origin, dest, args.vehicle, args.forecast, args.horizon)
    if not res["ok"]:
        raise SystemExit(f"No route: {res['reason']}")

    now, free = res["now"], res["free"]
    print(f"vehicle: {VEHICLES[args.vehicle]['label']}")
    print(f"live readings available for {res['live_segments']:,} segments\n")
    print(f"fastest route now : {now['metres']/1000:.1f} km, {_fmt(now['seconds'])}, "
          f"{len(now['seg_ids'])} segments")
    if free:
        delay = now["seconds"] - free["seconds"]
        print(f"same trip at free flow: {_fmt(free['seconds'])}"
              f"   (traffic is costing {_fmt(max(0, delay))})")
    if res["detour_saving"] is not None:
        if res["detour_saving"] > 0:
            print(f"\ntraffic-aware routing picks a different path, saving "
                  f"{_fmt(res['detour_saving'])} over the free-flow-optimal route")
        else:
            print("\nsame path is optimal under both; traffic is not bad enough to reroute")
    else:
        print("\nfree-flow and live routing agree on the path")

    if res["predicted"]:
        p, h = res["predicted"], res["horizon_min"]
        delta = res["now_route_under_forecast"] - now["seconds"]
        word = "slower" if delta >= 0 else "faster"
        print(f"\nforecast {h} min ahead:")
        print(f"  this route is predicted to take {_fmt(res['now_route_under_forecast'])} "
              f"({_fmt(abs(delta))} {word} than now)")
        if p["reroutes"]:
            print(f"  routing on the forecast picks a different path: "
                  f"{p['metres']/1000:.1f} km, {_fmt(p['seconds'])}")
        else:
            print("  the forecast does not change the recommended path")

    if args.steps:
        print(f"\n{len(res['steps'])} directions:")
        for i, s in enumerate(res["steps"], 1):
            dist = f"{s['metres']/1000:.1f} km" if s["metres"] >= 1000 else f"{s['metres']} m"
            tail = f"  ({dist}, {_fmt(s['seconds'])})" if s["metres"] else ""
            print(f"  {i:>2}. {s['instruction']}{tail}")


if __name__ == "__main__":
    main()
