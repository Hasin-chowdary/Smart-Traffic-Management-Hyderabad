"""Diagram builders for the final project report.

Kept separate from the report text so each diagram can be revised on its own.
Primitives come from diagrams.py.
"""
from __future__ import annotations

from reportlab.lib import colors

import diagrams as dg
from diagrams import (actor, arrow, box, diamond, end_node, entity, label,
                      lifeline, new, oval, rounded, start_node)

AMBER = dg.AMBER
INK = dg.INK


# ---------------------------------------------------------------- architecture
def architecture():
    d = new(470, 396)
    layers = [
        ("Presentation", 340, dg.FILL_UI,
         [("Web Dashboard", 78, 185), ("Public Tunnel (Cloudflare)", 283, 185)]),
        ("Application", 274, dg.FILL_PROC,
         [("REST API (FastAPI)", 78, 120), ("Routing Engine", 213, 120),
          ("Geocoding", 348, 120)]),
        ("Machine Learning", 208, dg.FILL_PROC,
         [("Feature Builder", 78, 120), ("Model Training", 213, 120),
          ("Forecast Generator", 348, 120)]),
        ("Data Processing", 142, dg.FILL_STORE,
         [("Conflation", 78, 90), ("Aggregation", 178, 90),
          ("Free-flow Baseline", 278, 90), ("Graph Builder", 378, 90)]),
        ("Data Acquisition", 76, dg.FILL_STORE,
         [("Tile Collector (scheduled)", 78, 185),
          ("Road Network Extractor", 283, 185)]),
        ("External Sources", 10, dg.FILL_EXT,
         [("TomTom Traffic & Search API", 78, 185), ("OpenStreetMap", 283, 185)]),
    ]
    for name, y, fill, boxes in layers:
        label(d, 70, y + 15, name, size=7, colour=AMBER, anchor="end", bold=True)
        for text, x, w in boxes:
            box(d, x, y, w, 34, text, fill=fill, size=7.6)
    for y in (76, 142, 208, 274, 340):
        arrow(d, 272, y - 8, 272, y, colour=dg.RULE, head=3.6)
    for y, t in ((62, "polls / downloads"), (128, "raw readings"),
                 (194, "speed matrix"), (260, "forecasts"), (326, "JSON over HTTP")):
        label(d, 278, y, t, size=6, anchor="start")
    return d


# ------------------------------------------------------------------- DFD 0
def dfd_level0():
    d = new(470, 210)
    box(d, 20, 150, 120, 40, "TomTom Traffic\n& Search API", fill=dg.FILL_EXT, size=7.4)
    box(d, 20, 30, 120, 40, "OpenStreetMap", fill=dg.FILL_EXT, size=7.4)
    box(d, 330, 90, 120, 40, "Commuter", fill=dg.FILL_EXT, size=7.4)

    d.add(dg.Circle(235, 110, 52, fillColor=dg.FILL_PROC,
                    strokeColor=dg.BODY, strokeWidth=1.0))
    label(d, 235, 122, "0", size=9, colour=INK, bold=True)
    label(d, 235, 108, "Traffic Prediction", size=7.2, colour=INK, bold=True)
    label(d, 235, 97, "and Route", size=7.2, colour=INK, bold=True)
    label(d, 235, 86, "Intelligence System", size=7.2, colour=INK, bold=True)

    arrow(d, 140, 170, 190, 140, "live traffic tiles", text_dy=7)
    arrow(d, 140, 50, 190, 82, "road network", text_dy=-9)
    arrow(d, 330, 100, 288, 100, "origin, destination, vehicle", text_dy=-9)
    arrow(d, 288, 124, 330, 124, "congestion, forecast, route", text_dy=6)
    label(d, 235, 14, "Level 0 (Context Diagram)", size=7, colour=AMBER, bold=True)
    return d


# ------------------------------------------------------------------- DFD 1
def dfd_level1():
    d = new(470, 428)
    # External entities
    box(d, 14, 380, 96, 34, "TomTom API", fill=dg.FILL_EXT, size=7.2)
    box(d, 360, 380, 96, 34, "OpenStreetMap", fill=dg.FILL_EXT, size=7.2)
    box(d, 186, 16, 98, 32, "Commuter", fill=dg.FILL_EXT, size=7.2)

    def proc(x, y, num, text):
        d.add(dg.Circle(x, y, 34, fillColor=dg.FILL_PROC, strokeColor=dg.BODY,
                        strokeWidth=0.9))
        label(d, x, y + 12, num, size=7.6, colour=INK, bold=True)
        for i, ln in enumerate(text.split("\n")):
            label(d, x, y + 1 - i * 8.4, ln, size=6.5, colour=INK)

    def store(x, y, w, num, name):
        d.add(dg.Rect(x, y, w, 20, fillColor=dg.FILL_STORE, strokeColor=dg.BODY,
                      strokeWidth=0.8))
        d.add(dg.Line(x + 20, y, x + 20, y + 20, strokeColor=dg.BODY, strokeWidth=0.8))
        label(d, x + 10, y + 7, num, size=6.5, colour=INK, bold=True)
        label(d, x + 20 + (w - 20) / 2, y + 7, name, size=6.5, colour=INK)

    proc(62, 320, "1.0", "Collect\nTraffic")
    proc(408, 320, "2.0", "Extract\nNetwork")
    proc(235, 246, "3.0", "Match and\nAggregate")
    proc(120, 160, "4.0", "Train and\nForecast")
    proc(350, 160, "5.0", "Plan\nRoute")
    proc(235, 88, "6.0", "Serve\nPortal")

    store(150, 352, 160, "D1", "Raw observations")
    store(14, 236, 130, "D2", "Road segments")
    store(326, 236, 130, "D3", "Speed matrix")
    store(14, 108, 130, "D4", "Forecasts")
    store(326, 108, 130, "D5", "Road graph")

    arrow(d, 110, 394, 150, 372, "tiles", text_dy=6)
    arrow(d, 62, 354, 62, 286, "poll", text_dx=-14)
    arrow(d, 96, 330, 150, 358, "readings", text_dy=6)
    arrow(d, 374, 394, 408, 356, "ways", text_dy=6)
    arrow(d, 386, 300, 144, 250, "segments", text_dy=7)
    arrow(d, 150, 358, 218, 274, "readings", text_dy=6)
    arrow(d, 144, 246, 201, 246, "geometry")
    arrow(d, 269, 246, 326, 246, "speed matrix")
    arrow(d, 326, 250, 154, 176, "matrix", text_dy=7)
    arrow(d, 120, 126, 120, 128 + 0, "", head=0)
    arrow(d, 108, 130, 84, 128, "predictions", text_dy=-9)
    arrow(d, 144, 118, 316, 152, "predicted speeds", text_dy=6)
    arrow(d, 386, 236, 386, 194, "topology", text_dx=26)
    arrow(d, 326, 140, 269, 104, "route", text_dy=-9)
    arrow(d, 144, 112, 201, 92, "forecasts", text_dy=-9)
    arrow(d, 235, 54, 235, 48, "")
    arrow(d, 218, 62, 205, 48, "map, forecast, route", text_dx=-6, text_dy=-9)
    arrow(d, 265, 48, 252, 62, "request", text_dx=32, text_dy=-2)
    label(d, 235, 4, "Level 1 (Detailed Data Flow)", size=7, colour=AMBER, bold=True)
    return d


# -------------------------------------------------------------------- ERD
def erd():
    d = new(470, 452)
    L, R = 14, 258
    entity(d, L, 438, 196, "SEGMENT (road piece)", [
        "*seg_id  (PK)", "name", "highway_class", "length_m", "oneway",
        "from_node", "to_node", "geometry"])
    entity(d, R, 438, 198, "TILE_ROAD (vendor shape)", [
        "*geom_key  (PK)", "tile", "road_type", "traffic_road_coverage", "wkt_geometry"])
    entity(d, R, 322, 198, "RAW_OBSERVATION", [
        "*geom_key  (FK)", "*ts_utc", "current_speed_kmh", "road_closure",
        "tier", "tiles_ok / tiles_total"])
    entity(d, L, 300, 196, "TILE_SEGMENT_MAP", [
        "*geom_key  (FK)", "*seg_id  (FK)", "weight", "mean_offset_m"])
    entity(d, L, 214, 196, "SEGMENT_OBSERVATION", [
        "*seg_id  (FK)", "*ts_utc", "speed_kmh", "road_closure"])
    entity(d, R, 196, 198, "FREEFLOW_BASELINE", [
        "*seg_id  (PK, FK)", "free_flow_kmh", "n_observations", "updated_utc"])
    entity(d, L, 118, 196, "FORECAST", [
        "*seg_id  (FK)", "*anchor_utc", "pred_15min", "pred_30min",
        "pred_45min", "pred_60min"])
    entity(d, R, 106, 198, "GRAPH_EDGE", ["*src_seg_id  (FK)", "*dst_seg_id  (FK)"])

    arrow(d, 210, 400, 258, 400, "matched to", dashed=True)
    arrow(d, 356, 380, 356, 340, "produces", text_dx=26)
    arrow(d, 258, 300, 210, 288, "aggregates into", text_dy=-9)
    arrow(d, 112, 262, 112, 232, "1:N", text_dx=-14)
    arrow(d, 210, 180, 258, 168, "derives", text_dy=-9)
    arrow(d, 112, 176, 112, 136, "input to", text_dx=-18)
    arrow(d, 258, 74, 210, 74, "connects", text_dy=-9)
    label(d, 235, 24, "PK = primary key   FK = foreign key   underlined = key attribute",
          size=6.4)
    return d


# --------------------------------------------------------------- sequence
def sequence():
    d = new(470, 424)
    top, bottom = 418, 34
    parts = [("Commuter", 40, dg.FILL_EXT), ("Web Dashboard", 128, dg.FILL_UI),
             ("REST API", 216, dg.FILL_PROC), ("Geocoder", 296, dg.FILL_PROC),
             ("TomTom Search", 376, dg.FILL_EXT), ("Routing Engine", 452, dg.FILL_PROC)]
    for name, cx, fill in parts:
        lifeline(d, cx, top, bottom, name, fill=fill, w=74)
    X = {n: cx for n, cx, _ in parts}
    y = 382
    for a, b, text, ret in [
        ("Commuter", "Web Dashboard", "types a destination", 0),
        ("Web Dashboard", "REST API", "GET /api/geocode?q=", 0),
        ("REST API", "Geocoder", "suggest(query)", 0),
        ("Geocoder", "TomTom Search", "search, bounded to Hyderabad", 0),
        ("TomTom Search", "Geocoder", "candidate places + scores", 1),
        ("Geocoder", "REST API", "ranked suggestions", 1),
        ("REST API", "Web Dashboard", "JSON list", 1),
        ("Commuter", "Web Dashboard", "selects place, taps Get directions", 0),
        ("Web Dashboard", "REST API", "GET /api/route?from&dest&vehicle", 0),
        ("REST API", "Routing Engine", "plan(origin, destination, vehicle)", 0),
    ]:
        arrow(d, X[a], y, X[b], y, text, dashed=bool(ret), size=6.2, text_dy=3.4)
        y -= 27
    d.add(dg.Line(X["Routing Engine"], y, X["Routing Engine"] + 17, y,
                  strokeColor=dg.RULE, strokeWidth=0.8))
    d.add(dg.Line(X["Routing Engine"] + 17, y, X["Routing Engine"] + 17, y - 18,
                  strokeColor=dg.RULE, strokeWidth=0.8))
    arrow(d, X["Routing Engine"] + 17, y - 18, X["Routing Engine"], y - 18)
    label(d, X["Routing Engine"] - 96, y - 10,
          "read predicted speeds, weight the graph,", size=6.2, anchor="start")
    label(d, X["Routing Engine"] - 96, y - 19,
          "run shortest path, build turn-by-turn steps", size=6.2, anchor="start")
    y -= 34
    for a, b, text in [("Routing Engine", "REST API", "path, distance, times, steps"),
                       ("REST API", "Web Dashboard", "route JSON"),
                       ("Web Dashboard", "Commuter", "map, summary and directions")]:
        arrow(d, X[a], y, X[b], y, text, dashed=True, size=6.2, text_dy=3.4)
        y -= 27
    return d


# --------------------------------------------------------------- activity
def activity():
    d = new(470, 560)
    cx = 168
    start_node(d, cx, 546)
    arrow(d, cx, 539, cx, 524)
    rounded(d, cx, 510, 168, 26, "Wait for the next scheduled poll")
    arrow(d, cx, 497, cx, 480)
    rounded(d, cx, 466, 168, 26, "Request map tiles from TomTom")
    arrow(d, cx, 453, cx, 432)
    diamond(d, cx, 412, 128, 42, "At least 90% of tiles returned?")
    arrow(d, cx + 64, 412, 356, 412, "no")
    rounded(d, 386, 412, 118, 26, "Discard the poll and retry",
            fill=colors.HexColor("#fbe6e6"))
    arrow(d, 386, 425, 386, 510)
    arrow(d, 386, 510, cx + 84, 510)
    arrow(d, cx, 391, cx, 372, "yes", text_dx=10)
    rounded(d, cx, 358, 168, 26, "Decode tiles and store readings")
    arrow(d, cx, 345, cx, 328)
    rounded(d, cx, 314, 168, 26, "Match new shapes to road segments")
    arrow(d, cx, 301, cx, 284)
    rounded(d, cx, 270, 168, 26, "Aggregate onto the 15-minute grid")
    arrow(d, cx, 257, cx, 236)
    diamond(d, cx, 216, 128, 42, "8 consecutive readings available?")
    arrow(d, cx + 64, 216, 356, 216, "no")
    rounded(d, 386, 216, 118, 30, "Keep previous forecast, mark it stale",
            fill=colors.HexColor("#fdf0e2"))
    arrow(d, 386, 201, 386, 120)
    arrow(d, 386, 120, 256, 120)
    arrow(d, cx, 195, cx, 176, "yes", text_dx=10)
    rounded(d, cx, 162, 168, 26, "Update free-flow baselines")
    arrow(d, cx, 149, cx, 132)
    rounded(d, cx, 118, 168, 26, "Generate 15/30/45/60-minute forecasts")
    arrow(d, cx, 105, cx, 88)
    rounded(d, cx, 74, 168, 26, "Serve maps, forecasts and routes", fill=dg.FILL_UI)
    arrow(d, cx, 61, cx, 42)
    end_node(d, cx, 32)
    return d


# --------------------------------------------------------------- use case
def use_case():
    d = new(470, 400)
    d.add(dg.Rect(112, 22, 250, 362, fillColor=colors.white,
                  strokeColor=dg.RULE, strokeWidth=0.9))
    label(d, 237, 368, "Traffic Prediction and Route Intelligence System",
          size=7.6, colour=INK, bold=True)
    for y, text in [(350, "View live congestion map"),
                    (312, "View predicted congestion"),
                    (274, "Plan a route between two places"),
                    (236, "Search for a place or building"),
                    (198, "View turn-by-turn directions"),
                    (160, "View worst affected roads"),
                    (122, "Collect live traffic data"),
                    (84, "Refresh forecasts"),
                    (46, "Train prediction models")]:
        oval(d, 237, y, 108, 16, text)
    actor(d, 48, 260, "Commuter")
    actor(d, 48, 96, "System Administrator")
    actor(d, 424, 250, "TomTom API")
    actor(d, 424, 96, "OpenStreetMap")
    for y in (350, 312, 274, 236, 198, 160):
        arrow(d, 66, 272, 129, y, head=3.2)
    for y in (122, 84, 46):
        arrow(d, 66, 108, 129, y, head=3.2)
    arrow(d, 406, 262, 345, 122, head=3.2)
    arrow(d, 406, 262, 345, 236, head=3.2)
    arrow(d, 406, 108, 345, 60, head=3.2)
    return d


# -------------------------------------------------------------- flowchart
def flowchart():
    """Flowchart for the map-matching (conflation) algorithm."""
    d = new(470, 516)
    cx = 150
    start_node(d, cx, 502)
    arrow(d, cx, 495, cx, 482)
    rounded(d, cx, 468, 190, 24, "Load tile shapes and road segments")
    arrow(d, cx, 456, cx, 442)
    rounded(d, cx, 428, 190, 24, "Project both to a metric coordinate system")
    arrow(d, cx, 416, cx, 402)
    rounded(d, cx, 388, 190, 24, "Sample a point every 50 m along each shape")
    arrow(d, cx, 376, cx, 362)
    rounded(d, cx, 348, 190, 24, "Find nearest segment to each sample point")
    arrow(d, cx, 336, cx, 316)

    diamond(d, cx, 294, 140, 44, "Distance <= 25 metres?")
    arrow(d, cx + 70, 294, 340, 294, "no")
    rounded(d, 380, 294, 110, 24, "Reject the point",
            fill=colors.HexColor("#fbe6e6"), size=7)
    arrow(d, cx, 272, cx, 250, "yes", text_dx=10)

    diamond(d, cx, 228, 140, 44, "Bearing agrees within 30 degrees?")
    arrow(d, cx + 70, 228, 340, 228, "no")
    rounded(d, 380, 228, 110, 30, "Reject: wrong carriageway",
            fill=colors.HexColor("#fbe6e6"), size=7)
    arrow(d, cx, 206, cx, 184, "yes", text_dx=10)

    rounded(d, cx, 170, 190, 24, "Accept the match for this point")
    arrow(d, cx, 158, cx, 142)
    rounded(d, cx, 128, 190, 24, "Group points by shape and segment")
    arrow(d, cx, 116, cx, 100)
    rounded(d, cx, 86, 190, 30,
            "Weight each pair by the number of matched points")
    arrow(d, cx, 71, cx, 52)
    rounded(d, cx, 38, 190, 24, "Write the shape to segment mapping",
            fill=dg.FILL_STORE)
    arrow(d, cx, 26, cx, 16)
    end_node(d, cx, 8)
    return d
