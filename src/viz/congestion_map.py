"""Interactive congestion map, with optional route overlay.

Colour is congestion *ratio* (current / free-flow), not raw speed: a service
road at 25 km/h is flowing freely while a ring road at 25 km/h is jammed, and
raw speed cannot tell those apart.

Run:
  python -m src.viz.congestion_map
  python -m src.viz.congestion_map --route 17.4435,78.3772:17.3616,78.4747
Writes: data/processed/congestion_map.html
"""
from __future__ import annotations

import argparse

import folium
import geopandas as gpd
import pandas as pd
from shapely import wkb

from src.config import CONFIG, data_path
from src.data.current import CONGESTED, SEVERE, latest_segment_speeds, summarise
from src.routing.router import _fmt, plan

# ratio upper bound -> (colour, label)
BANDS = [
    (SEVERE,    "#d62728", f"severe (<{SEVERE:.0%} of free flow)"),
    (CONGESTED, "#ff7f0e", f"congested ({SEVERE:.0%}-{CONGESTED:.0%})"),
    (0.8,       "#e8c500", "slow (60-80%)"),
    (10.0,      "#2ca02c", "free flowing (>80%)"),
]


def colour_for(ratio: float) -> str:
    for upper, colour, _ in BANDS:
        if ratio < upper:
            return colour
    return BANDS[-1][1]


def build_layer(area: str, max_segments: int) -> gpd.GeoDataFrame:
    segs = gpd.read_parquet(data_path("network", "segments.parquet"))
    live = latest_segment_speeds()
    if live.empty:
        raise SystemExit("No polls collected yet — run the collector first.")

    gdf = segs.merge(live, on="seg_id", how="inner")
    gdf = gdf[gdf["ratio"].notna()]
    if gdf.empty:
        raise SystemExit(
            "No segments have a free-flow baseline yet. Run "
            "`python -m src.data.aggregate` then `python -m src.data.freeflow`.")

    north, south, east, west = CONFIG["city"]["areas"][area]
    gdf = gdf.cx[west:east, south:north]

    # Busiest first, so a truncated map still shows the interesting roads.
    if len(gdf) > max_segments:
        gdf = gdf.nsmallest(max_segments, "ratio")
    gdf["colour"] = gdf["ratio"].map(colour_for)
    return gdf


def add_legend(m: folium.Map, stats: dict, n_drawn: int) -> None:
    rows = "".join(
        f'<div><span style="background:{c};width:14px;height:4px;'
        f'display:inline-block;vertical-align:middle"></span> {label}</div>'
        for _, c, label in BANDS)
    as_of = str(stats["as_of"])[:16].replace("T", " ") if stats["as_of"] else "unknown"
    html = f"""
    <div style="position:fixed;bottom:20px;left:20px;z-index:9999;
                background:rgba(255,255,255,.95);padding:10px 12px;
                border:1px solid #999;border-radius:6px;font:12px sans-serif">
      <b>Hyderabad traffic</b><br>
      <span style="color:#555">as of {as_of} UTC</span><br>
      <div style="margin:6px 0">{rows}</div>
      <span style="color:#555">{n_drawn:,} segments drawn ·
      {stats['congested']:,} congested · {stats['severe']:,} severe</span>
    </div>"""
    m.get_root().html.add_child(folium.Element(html))


def add_route(m: folium.Map, origin, dest) -> None:
    res = plan(origin, dest)
    if not res["ok"]:
        print(f"  route skipped: {res['reason']}")
        return

    segs = gpd.read_parquet(data_path("network", "segments.parquet"))
    by_id = segs.set_index("seg_id")
    now = res["now"]

    line_pts: list[tuple[float, float]] = []
    for sid in now["seg_ids"]:
        geom = by_id.loc[sid, "geometry"]
        line_pts.extend((y, x) for x, y in geom.coords)

    fg = folium.FeatureGroup(name="recommended route", show=True)
    folium.PolyLine(line_pts, color="#1f77b4", weight=6, opacity=0.85,
                    tooltip=(f"{now['metres']/1000:.1f} km · {_fmt(now['seconds'])} "
                             f"now vs {_fmt(res['free']['seconds'])} at free flow"
                             if res["free"] else f"{_fmt(now['seconds'])}")).add_to(fg)
    folium.Marker(origin, tooltip="origin",
                  icon=folium.Icon(color="green", icon="play")).add_to(fg)
    folium.Marker(dest, tooltip="destination",
                  icon=folium.Icon(color="red", icon="stop")).add_to(fg)
    fg.add_to(m)
    print(f"  route: {now['metres']/1000:.1f} km, {_fmt(now['seconds'])}")


def _latlon(s: str) -> tuple[float, float]:
    lat, lon = (float(p) for p in s.split(","))
    return lat, lon


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--area", default="ghmc", choices=list(CONFIG["city"]["areas"]))
    ap.add_argument("--max-segments", type=int, default=8000)
    ap.add_argument("--route", help="lat,lon:lat,lon to overlay a recommended route")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    gdf = build_layer(args.area, args.max_segments)
    stats = summarise(latest_segment_speeds())
    print(f"{len(gdf):,} segments with a baseline in {args.area}")
    print(f"  congested {stats['congested']:,} · severe {stats['severe']:,} "
          f"· closed {stats['closed']:,}")

    # Midpoint of the bounds: centroids of lon/lat geometries are ill-defined
    # without reprojecting, and the map only needs a sensible starting view.
    west, south, east, north = gdf.total_bounds
    centre = [(south + north) / 2, (west + east) / 2]
    # CARTO basemaps now require an API key and watermark the map without one.
    m = folium.Map(location=centre, zoom_start=12, tiles="openstreetmap")

    folium.GeoJson(
        gdf[["geometry", "colour", "name", "highway", "speed_kmh",
             "free_flow_kmh", "ratio"]].to_json(),
        style_function=lambda f: {"color": f["properties"]["colour"],
                                  "weight": 3, "opacity": 0.8},
        tooltip=folium.GeoJsonTooltip(
            fields=["name", "highway", "speed_kmh", "free_flow_kmh", "ratio"],
            aliases=["road", "class", "now km/h", "free-flow km/h", "ratio"]),
        name="congestion",
    ).add_to(m)

    if args.route:
        a, b = args.route.split(":")
        add_route(m, _latlon(a), _latlon(b))

    folium.LayerControl().add_to(m)
    add_legend(m, stats, len(gdf))

    out = args.out or data_path("processed", "congestion_map.html")
    m.save(str(out))
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
