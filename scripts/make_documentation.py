"""Generate the formal project documentation PDF.

Abstract, introduction, literature survey, proposed system, requirements and
the five standard UML/design diagrams, all drawn as vectors.

Run:  .venv\\Scripts\\python.exe scripts/make_documentation.py
Writes: Smart_Traffic_Hyderabad_Documentation.pdf
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, ListFlowable,
                                ListItem, PageBreak, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)

import diagrams as dg
from diagrams import (activation, actor, arrow, box, diamond, end_node, entity,
                      label, lifeline, new, oval, rounded, start_node)

AUTHOR = "Sai Hasin Chowdary Gudapati"
ROLL_NO = "24211A6799"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Smart_Traffic_Hyderabad_Documentation.pdf"

INK, BODY, MUTED = dg.INK, dg.BODY, dg.MUTED
RULE = colors.HexColor("#d4dae2")
SUNK = colors.HexColor("#eef1f5")
AMBER = dg.AMBER

S = getSampleStyleSheet()
title = ParagraphStyle("t", parent=S["Title"], fontName="Times-Bold", fontSize=24,
                       leading=29, textColor=INK, spaceAfter=6)
sub = ParagraphStyle("sub", parent=S["Normal"], fontName="Helvetica", fontSize=12,
                     leading=17, textColor=MUTED, alignment=TA_CENTER, spaceAfter=5)
h1 = ParagraphStyle("h1", parent=S["Heading1"], fontName="Times-Bold", fontSize=16,
                    leading=20, textColor=INK, spaceBefore=15, spaceAfter=7)
h2 = ParagraphStyle("h2", parent=S["Heading2"], fontName="Helvetica-Bold",
                    fontSize=11, leading=14, textColor=AMBER, spaceBefore=11,
                    spaceAfter=4)
body = ParagraphStyle("b", parent=S["Normal"], fontName="Helvetica", fontSize=9.8,
                      leading=14.4, textColor=BODY, alignment=TA_JUSTIFY, spaceAfter=7)
lead = ParagraphStyle("lead", parent=body, fontSize=10.4, leading=15.4,
                      textColor=MUTED, spaceAfter=9)
bul = ParagraphStyle("bl", parent=body, spaceAfter=3, alignment=0)
cap = ParagraphStyle("cap", parent=body, fontSize=8.5, leading=11.6, textColor=MUTED,
                     alignment=TA_CENTER, spaceBefore=5, spaceAfter=13)
mono = ParagraphStyle("m", parent=S["Normal"], fontName="Courier", fontSize=8.2,
                      leading=11.4, textColor=INK, backColor=SUNK, borderPadding=7,
                      spaceBefore=4, spaceAfter=9)

story: list = []
FIG = {"n": 0}


def P(t, s=body):
    story.append(Paragraph(t, s))


def H1(t):
    story.append(Paragraph(t, h1))


def H2(t):
    story.append(Paragraph(t, h2))


def bullets(items):
    story.append(ListFlowable(
        [ListItem(Paragraph(i, bul), leftIndent=13, value="circle") for i in items],
        bulletType="bullet", leftIndent=13, bulletFontSize=6, spaceAfter=8))


def code(t):
    story.append(Paragraph(t.replace("\n", "<br/>").replace(" ", "&nbsp;"), mono))


def figure(drawing, caption):
    FIG["n"] += 1
    story.append(KeepTogether([drawing, Paragraph(
        f"<b>Fig. {FIG['n']}</b> &nbsp; {caption}", cap)]))


def table(rows, widths, right=(), header=True, small=8.6):
    data = [[Paragraph(f"<b>{c}</b>" if header and r == 0 else str(c),
                       ParagraphStyle("c", parent=body, fontSize=small, leading=11.8,
                                      alignment=2 if (ci in right and r > 0) else 0,
                                      spaceAfter=0))
             for ci, c in enumerate(row)] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 4.5),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
          ("LEFTPADDING", (0, 0), (-1, -1), 6),
          ("RIGHTPADDING", (0, 0), (-1, -1), 6),
          ("LINEBELOW", (0, 0), (-1, -2), 0.4, RULE),
          ("BOX", (0, 0), (-1, -1), 0.6, RULE)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), SUNK),
               ("LINEBELOW", (0, 0), (-1, 0), 0.8, RULE)]
    t.setStyle(TableStyle(st))
    story.append(t)
    story.append(Spacer(1, 9))


# ======================================================================
#  DIAGRAMS
# ======================================================================
def d_architecture():
    # Boxes start at x=78 so the right-aligned layer labels have their own
    # column and cannot be clipped by the first box in each row.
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
         [("TomTom Traffic & Search API", 78, 185),
          ("OpenStreetMap", 283, 185)]),
    ]
    for name, y, fill, boxes in layers:
        label(d, 70, y + 15, name, size=7, colour=AMBER, anchor="end", bold=True)
        for text, x, w in boxes:
            box(d, x, y, w, 34, text, fill=fill, size=7.6)

    for y in (76, 142, 208, 274, 340):
        arrow(d, 272, y - 8, 272, y, colour=dg.RULE, head=3.6)
    for y, text in ((62, "polls / downloads"), (128, "raw readings"),
                    (194, "speed matrix"), (260, "forecasts"),
                    (326, "JSON over HTTP")):
        label(d, 278, y, text, size=6, anchor="start")
    return d


def d_er():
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
    entity(d, R, 106, 198, "GRAPH_EDGE", [
        "*src_seg_id  (FK)", "*dst_seg_id  (FK)"])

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


def d_sequence():
    d = new(470, 424)
    top, bottom = 418, 34
    parts = [("Commuter", 40, dg.FILL_EXT), ("Web Dashboard", 128, dg.FILL_UI),
             ("REST API", 216, dg.FILL_PROC), ("Geocoder", 296, dg.FILL_PROC),
             ("TomTom Search", 376, dg.FILL_EXT), ("Routing Engine", 452, dg.FILL_PROC)]
    for name, cx, fill in parts:
        lifeline(d, cx, top, bottom, name, fill=fill, w=74)

    X = {n: cx for n, cx, _ in parts}
    y = 382
    steps = [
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
    ]
    for a, b, text, ret in steps:
        arrow(d, X[a], y, X[b], y, text, dashed=bool(ret), size=6.2, text_dy=3.4)
        y -= 27

    # Self-call: the routing engine reads forecasts and searches the graph.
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

    for a, b, text in [
        ("Routing Engine", "REST API", "path, distance, times, steps"),
        ("REST API", "Web Dashboard", "route JSON"),
        ("Web Dashboard", "Commuter", "map, summary and directions"),
    ]:
        arrow(d, X[a], y, X[b], y, text, dashed=True, size=6.2, text_dy=3.4)
        y -= 27
    return d


def d_activity():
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
    rounded(d, 386, 216, 118, 30, "Keep the previous forecast and mark it stale",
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


def d_usecase():
    d = new(470, 400)
    d.add(dg.Rect(112, 22, 250, 362, fillColor=colors.white,
                  strokeColor=dg.RULE, strokeWidth=0.9))
    label(d, 237, 368, "Traffic Prediction and Route Intelligence System",
          size=7.6, colour=INK, bold=True)

    cases = [
        (350, "View live congestion map"),
        (312, "View predicted congestion"),
        (274, "Plan a route between two places"),
        (236, "Search for a place or building"),
        (198, "View turn-by-turn directions"),
        (160, "View worst affected roads"),
        (122, "Collect live traffic data"),
        (84, "Refresh forecasts"),
        (46, "Train prediction models"),
    ]
    for y, text in cases:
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


# ======================================================================
#  DOCUMENT
# ======================================================================
story.append(Spacer(1, 40 * mm))
P("Smart Traffic Prediction and<br/>Route Intelligence for Hyderabad", title)
P("Project Documentation", sub)
story.append(Spacer(1, 12 * mm))
P(AUTHOR, ParagraphStyle("a", parent=sub, fontName="Helvetica-Bold", fontSize=13,
                         textColor=INK, spaceAfter=3))
P(f"Roll No. {ROLL_NO}", ParagraphStyle("r", parent=sub, fontName="Courier",
                                        fontSize=11))
story.append(Spacer(1, 6 * mm))
P("August &ndash; September 2026", sub)
story.append(PageBreak())

# ---------------------------------------------------------------- abstract
H1("1. Abstract")
P("Urban traffic congestion in Hyderabad imposes measurable costs in travel time, fuel and "
  "air quality, and existing navigation services report conditions as they are now rather "
  "than as they will be when a journey is actually under way. This project designs, builds "
  "and evaluates a working platform that monitors, predicts and routes around congestion "
  "across the Hyderabad metropolitan region.", lead)

P("Live traffic is collected from the TomTom Vector Flow Tile service and matched "
  "geometrically onto a road network extracted from OpenStreetMap, producing a continuously "
  "updated record of speed on 16,242 road segments. Congestion is expressed as the ratio of "
  "current speed to each segment's own free-flow baseline, which is derived from collected "
  "history rather than assumed, so that a narrow residential lane and an expressway are "
  "judged against their own norms.")

P("The road network is represented as a line graph in which segments are nodes and an edge "
  "exists wherever traffic can flow from one segment into the next. Eleven forecasting "
  "methods were implemented and evaluated on identical held-out data, spanning trivial "
  "baselines, classical regression, tree ensembles, recurrent neural networks and "
  "spatio-temporal graph neural networks. Predictions are produced at four horizons of 15, "
  "30, 45 and 60 minutes for every monitored segment, and feed a routing engine that "
  "computes shortest paths over predicted travel time with turn-by-turn directions and "
  "vehicle-specific profiles.")

P("Evaluated on whole held-out days, the leading five methods were separated by 0.08 km/h "
  "of mean absolute error, a difference not distinguishable at this sample size. Notably, a "
  "gradient-boosted tree ensemble trained in nine seconds matched a spatio-temporal graph "
  "network requiring seventy-one minutes, while spatial-only ablations performed no better "
  "than a historical-average baseline. The evidence therefore indicates that at three weeks "
  "of collected data the predictive signal resides almost entirely in each segment's own "
  "temporal history rather than in its network neighbours. The complete system, including a "
  "live web portal, is operational against real Hyderabad traffic.")

H2("Keywords")
P("Traffic prediction; spatio-temporal graph neural networks; LSTM; map matching; "
  "geospatial data; shortest-path routing; time-series forecasting; OpenStreetMap.")

story.append(PageBreak())

# ------------------------------------------------------------ introduction
H1("2. Introduction")

H2("2.1  Background")
P("Hyderabad's road network carries several million vehicle trips daily across an area "
  "exceeding 7,000 square kilometres under the Hyderabad Metropolitan Development "
  "Authority. Congestion is neither uniform nor static: it concentrates on arterial "
  "corridors, peaks sharply during morning and evening commuting windows, and propagates "
  "backwards from bottlenecks into connected roads.")
P("Commercial navigation applications display current conditions well. They are, however, "
  "fundamentally reactive: a route computed from present speeds becomes progressively less "
  "accurate as a journey proceeds, because the traffic a driver meets in the final quarter "
  "of a trip is not the traffic measured at departure.")

H2("2.2  Problem statement")
P("Given live but rate-limited traffic observations and a static road network, construct a "
  "system that (i) maintains an accurate real-time picture of congestion across an entire "
  "metropolitan region, (ii) forecasts segment-level speed over a one-hour horizon, and "
  "(iii) recommends routes optimised against predicted rather than current travel time, "
  "subject to a data budget of 2,500 API requests per day.")

H2("2.3  Objectives")
bullets([
    "Design a collection strategy that covers a 7,200 km&sup2; region within a free-tier "
    "API quota.",
    "Extract and segment the Hyderabad road network, and represent it as a graph suitable "
    "for spatio-temporal learning.",
    "Match vendor traffic geometry onto that network, since the two share no identifiers.",
    "Establish per-segment free-flow baselines from observed data.",
    "Implement and rigorously compare forecasting methods across classical, sequential and "
    "graph-based families.",
    "Build a routing engine operating on predicted travel times, with turn-by-turn guidance.",
    "Deliver a live, publicly reachable web portal presenting the whole system.",
])

H2("2.4  Scope and limitations")
P("The system covers the GHMC core at fine resolution and the wider HMDA region at coarse "
  "resolution. Forecast horizons extend to one hour. Incident-level causes such as "
  "accidents, roadworks and weather are outside scope: the system observes their effect on "
  "speed but is given no explicit knowledge of them. Since the data source reports only the "
  "present, no historical archive could be obtained, and the training record begins on the "
  "day collection commenced.")

story.append(PageBreak())

# ------------------------------------------------------- literature survey
H1("3. Literature Survey")
P("Short-term traffic forecasting has progressed through three broad phases: statistical "
  "time-series models, general machine learning, and deep learning that treats the road "
  "network explicitly as a graph.", lead)

table([
    ["Work", "Contribution", "Relevance to this project"],
    ["Hochreiter &amp; Schmidhuber (1997), <i>Long Short-Term Memory</i>",
     "Recurrent architecture with gated memory, addressing vanishing gradients over long "
     "sequences.",
     "Implemented as the principal sequence baseline; became the deployed model."],
    ["Cho et al. (2014), <i>Learning Phrase Representations using RNN Encoder&ndash;Decoder</i>",
     "Introduced the Gated Recurrent Unit, a simplified gated recurrence.",
     "Implemented as an alternative sequence model; performed within noise of the LSTM."],
    ["Vlahogianni et al. (2014), <i>Short-term traffic forecasting: Where we are and where "
     "we're going</i>",
     "Survey identifying evaluation weaknesses and the need for spatial context.",
     "Motivated the held-out-by-day evaluation protocol and the movers-based metric."],
    ["Chen &amp; Guestrin (2016), <i>XGBoost: A Scalable Tree Boosting System</i>",
     "Efficient gradient boosting, strong on tabular problems.",
     "Included as a serious competitor; matched deep models at a fraction of training cost."],
    ["Kipf &amp; Welling (2017), <i>Semi-Supervised Classification with Graph Convolutional "
     "Networks</i>",
     "Spectral graph convolution simplified to a first-order neighbourhood aggregation.",
     "Implemented as the spatial operator in STGCN and as a spatial-only ablation."],
    ["Boeing (2017), <i>OSMnx</i>",
     "Toolkit for downloading and analysing street networks from OpenStreetMap.",
     "Used to extract and simplify the Hyderabad road network."],
    ["Li et al. (2018), <i>Diffusion Convolutional Recurrent Neural Network</i> (DCRNN)",
     "Models traffic as a diffusion process on a directed graph, coupled with recurrence; "
     "introduced the METR-LA and PEMS-BAY benchmarks.",
     "Basis for the bidirectional diffusion model implemented here as DCRNN-lite."],
    ["Yu et al. (2018), <i>Spatio-Temporal Graph Convolutional Networks</i> (STGCN)",
     "Purely convolutional design alternating temporal and graph convolutions.",
     "Implemented directly; the closest architecture to this project's stated aim."],
    ["Veli&ccaron;kovi&cacute; et al. (2018), <i>Graph Attention Networks</i>",
     "Learns attention weights over neighbours rather than fixed coefficients.",
     "Implemented with sparse attention as a spatial-only ablation."],
    ["Wu et al. (2019), <i>Graph WaveNet</i>",
     "Adaptive adjacency learned from data, with dilated temporal convolutions.",
     "Informed the design; the adaptive-adjacency extension is identified as future work."],
], [56 * mm, 55 * mm, 55 * mm], small=7.9)

H2("3.1  Observations from the literature")
bullets([
    "<b>Benchmarks assume abundant history.</b> METR-LA and PEMS-BAY provide four and six "
    "months of five-minute readings respectively, yielding tens of thousands of time steps. "
    "A project collecting its own data operates at a very different scale, and conclusions "
    "drawn on those benchmarks do not transfer automatically.",
    "<b>Sensor networks differ from vendor APIs.</b> Published work generally assumes fixed "
    "loop detectors with stable identifiers. Commercial traffic APIs return geometry without "
    "identity, which introduces a map-matching stage absent from the literature.",
    "<b>Reported gains are often small and aggregate.</b> Improvements of a few percent in "
    "mean absolute error are common, computed across all sensors and times, including the "
    "large majority where traffic is not changing.",
])

H2("3.2  Identified gap")
P("The literature establishes that spatio-temporal graph networks outperform temporal-only "
  "models given months of dense sensor data. It does not establish at what data volume that "
  "advantage begins, nor whether it holds when observations come from a rate-limited "
  "commercial API rather than a dedicated sensor network. This project addresses that gap "
  "directly by implementing both families under identical conditions and reporting the "
  "outcome without adjustment.")

story.append(PageBreak())

# --------------------------------------------------------- proposed system
H1("4. Proposed System")
P("A six-layer pipeline converting rate-limited vendor observations into live congestion "
  "intelligence, forecasts and route recommendations.", lead)

H2("4.1  Module 1 &mdash; Data acquisition")
P("Traffic is obtained from TomTom Vector Flow Tiles, in which a single request returns "
  "every road within one map tile. This is the decisive design choice: the per-point "
  "alternative would require millions of daily requests to cover the region, whereas tiles "
  "require ninety-one. Collection is tiered, spending fine temporal resolution on the "
  "congested core and coarse resolution on the sparsely trafficked periphery.")
table([
    ["Tier", "Coverage", "Zoom", "Tiles", "Peak", "Off-peak", "Requests/day"],
    ["core", "GHMC, ~650 km&sup2;", "13", "49", "15 min", "120 min", "2,107"],
    ["region", "HMDA, ~7,200 km&sup2;", "11", "42", "180 min", "180 min", "336"],
    ["", "", "", "91", "", "<b>Total</b>", "<b>2,443 / 2,500</b>"],
], [17 * mm, 36 * mm, 14 * mm, 14 * mm, 20 * mm, 22 * mm, 28 * mm], right=(3, 6))

H2("4.2  Module 2 &mdash; Road network and graph construction")
P("The drivable network is extracted from OpenStreetMap and divided into segments of at "
  "most 800 metres, giving 21,744 segments from 20,266 source ways. Two distinct graphs are "
  "derived. The <b>line graph</b> treats segments as nodes, connected where traffic can flow "
  "between them, and is the representation consumed by the forecasting models. The "
  "<b>road graph</b> treats junctions as nodes and segments as weighted edges, and is used "
  "for shortest-path routing. Conflating these two representations would be a correctness "
  "error, and they are maintained separately throughout.")

H2("4.3  Module 3 &mdash; Map matching (conflation)")
P("Vendor geometry carries no persistent identifier, and its shapes are re-cut whenever "
  "observed speed changes; measurements showed approximately 14 per cent of shapes altering "
  "between consecutive polls. Identity must therefore be supplied by the road network. "
  "Points are sampled every 50 metres along each vendor shape and snapped to the nearest "
  "segment within 25 metres whose local bearing agrees within 30 degrees. The bearing "
  "constraint prevents the carriageways of divided highways, typically 20 metres apart and "
  "antiparallel, from being confused. The procedure matches 75 per cent of segments at a "
  "mean offset of 3.0 metres.")

H2("4.4  Module 4 &mdash; Baselines and feature engineering")
P("Free-flow speed is computed as the 95th percentile of each segment's own observed "
  "speeds, which both matches the accepted definition and avoids the vendor's relative "
  "endpoint, found to omit 38 per cent of the network. Readings are binned onto a regular "
  "15-minute grid. Cyclical time features encode time of day and day of week as sine and "
  "cosine pairs so that adjacent times remain adjacent numerically, and each segment is "
  "standardised against its own mean and variance.")

H2("4.5  Module 5 &mdash; Forecasting")
P("Eleven models are implemented behind a common interface and evaluated on one identical "
  "held-out set: persistence and historical average as trivial baselines; ridge regression, "
  "random forest and XGBoost as classical methods; LSTM and GRU as sequence models; GCN and "
  "GAT as spatial-only ablations; and STGCN and a bidirectional-diffusion DCRNN variant as "
  "spatio-temporal models. Held-out data comprises whole calendar days, and only genuinely "
  "observed values are scored.")

H2("4.6  Module 6 &mdash; Routing and presentation")
P("Travel time per segment is computed from predicted speed, and Dijkstra's algorithm finds "
  "the minimum-time path over the road graph. Turn-by-turn instructions are generated from "
  "the bearing change at each junction, with consecutive segments on the same road merged. "
  "Vehicle profiles adjust speed and permitted roads. A FastAPI service exposes the data, "
  "and a Leaflet dashboard presents live and predicted congestion, route planning and "
  "address search.")

story.append(PageBreak())

# ------------------------------------------------------------- advantages
H1("5. Advantages of the Proposed System")
bullets([
    "<b>Predictive rather than reactive.</b> Routes are optimised against forecast "
    "conditions, addressing the mismatch between conditions at departure and conditions "
    "encountered mid-journey.",
    "<b>Region-wide coverage within a free quota.</b> The tile-based strategy attains "
    "metropolitan coverage for 2,443 requests per day, where the conventional per-point "
    "approach would demand millions.",
    "<b>Congestion judged per road, not by absolute speed.</b> Comparing each segment "
    "against its own empirical baseline correctly distinguishes a service road operating "
    "normally at 25 km/h from an expressway obstructed at the same speed.",
    "<b>Self-improving baselines.</b> Free-flow speeds are estimated from accumulated "
    "observations and sharpen with continued collection, requiring no external reference "
    "and consuming no additional quota.",
    "<b>Honest evaluation by construction.</b> Held-out whole days, masked interpolated "
    "values, and reporting on the subset where traffic actually changes prevent the "
    "flattering but misleading aggregate statistics common in this domain.",
    "<b>Explicit uncertainty about freshness.</b> Forecasts carry their anchor timestamp "
    "and age; a stale prediction is displayed as stale rather than presented with unearned "
    "confidence.",
    "<b>Resilient collection.</b> Each poll is written independently, partial polls are "
    "rejected rather than recorded, and repeated failures halt collection instead of "
    "exhausting the quota.",
    "<b>Multi-modal routing.</b> Distinct profiles for car, motorcycle and bicycle, the "
    "last correctly avoiding motorways.",
    "<b>Address-level usability.</b> Geocoding resolves named apartment complexes absent "
    "from public map data, which matters materially for Indian addresses.",
    "<b>Reproducible and inspectable.</b> Every stage is a separate command operating on "
    "durable files, so any intermediate result can be examined independently.",
])

# ----------------------------------------------------------- requirements
H1("6. Hardware and Software Requirements")

H2("6.1  Hardware requirements")
table([
    ["Component", "Minimum", "As used in development"],
    ["Processor", "Dual-core x86-64, 2.0 GHz", "Multi-core x86-64"],
    ["Memory", "8 GB RAM", "16 GB RAM"],
    ["Storage", "10 GB free", "~600 MB used at 23 days of collection"],
    ["Network", "Broadband, continuous", "Domestic broadband"],
    ["Graphics", "None; CPU-only training", "None"],
], [34 * mm, 52 * mm, 64 * mm])
P("Peak memory occurs during map matching, at approximately 1.2 GB. Model training is "
  "CPU-bound and requires no accelerator: the deployed model trains in about 24 minutes on "
  "a standard laptop processor.")

H2("6.2  Software requirements")
table([
    ["Category", "Software", "Purpose"],
    ["Operating system", "Windows 11 / Ubuntu 22.04+", "Development and deployment"],
    ["Runtime", "Python 3.12", "All application code"],
    ["Data handling", "pandas, NumPy, PyArrow", "Tabular processing and storage"],
    ["Geospatial", "GeoPandas, Shapely, OSMnx, pyproj",
     "Road network, geometry, projections"],
    ["Tile decoding", "mapbox-vector-tile, protobuf", "Decoding vendor traffic tiles"],
    ["Networking", "httpx, tenacity", "Concurrent API access with retry"],
    ["Machine learning", "PyTorch, scikit-learn, XGBoost", "All eleven forecasting models"],
    ["Graph algorithms", "NetworkX", "Graph construction and shortest paths"],
    ["Web service", "FastAPI, Uvicorn", "REST API and hosting"],
    ["Front end", "Leaflet, HTML5, CSS3, JavaScript", "Interactive map interface"],
    ["Reporting", "ReportLab", "Documentation generation"],
    ["External services", "TomTom Traffic &amp; Search API, OpenStreetMap",
     "Live traffic, geocoding, base map"],
], [30 * mm, 55 * mm, 65 * mm])

story.append(PageBreak())

# ---------------------------------------------------------- architecture
H1("7. System Architecture")
P("The system is organised into six layers, each depending only on the layer beneath it. "
  "Data flows upward from external sources to the browser; no layer reaches past its "
  "immediate neighbour.", lead)

figure(d_architecture(), "System architecture: six layers from external data sources "
                         "through acquisition, processing and learning to presentation.")

H2("7.1  Layer responsibilities")
table([
    ["Layer", "Responsibility", "Principal components"],
    ["External Sources", "Supply live traffic and static road geometry",
     "TomTom Traffic and Search APIs; OpenStreetMap"],
    ["Data Acquisition", "Fetch on schedule, validate, persist immutably",
     "Tile collector with tiered scheduler; network extractor"],
    ["Data Processing", "Give readings a stable identity and regular shape",
     "Conflation; aggregation; free-flow estimation; graph builder"],
    ["Machine Learning", "Learn temporal and spatial structure, emit forecasts",
     "Feature builders; eleven models; production trainer; predictor"],
    ["Application", "Answer questions about the current and future network",
     "REST API; routing engine; geocoder"],
    ["Presentation", "Render the network for a human, anywhere",
     "Leaflet dashboard; public tunnel"],
], [32 * mm, 56 * mm, 62 * mm])

H2("7.2  Rationale for the layering")
P("Two properties motivate this separation. First, the acquisition layer is the only "
  "component that consumes API quota, so isolating it makes the system's single scarce "
  "resource easy to reason about and impossible to overspend from elsewhere. Second, every "
  "layer communicates through durable files rather than in-memory objects, which means any "
  "stage can be re-run independently, inspected in isolation, or replaced without "
  "disturbing its neighbours. Collection continues uninterrupted while models are retrained.")


# ------------------------------------------------------------ ER diagram
H1("8. Entity&ndash;Relationship Diagram")
P("The persistent data model. All entities are stored as columnar Parquet files rather "
  "than in a relational database; keys and relationships are enforced by the processing "
  "code.", lead)

figure(d_er(), "Entity-relationship diagram of the persistent data model.")

H2("8.1  Entity descriptions")
table([
    ["Entity", "Description", "Key"],
    ["SEGMENT", "A stretch of road up to 800 m, derived from OpenStreetMap",
     "seg_id"],
    ["TILE_ROAD", "A road shape as returned by the vendor, identified by a hash of its "
     "geometry", "geom_key"],
    ["TILE_SEGMENT_MAP", "Map-matching result linking vendor shapes to road segments, with "
     "match strength", "geom_key + seg_id"],
    ["RAW_OBSERVATION", "One speed reading for one vendor shape at one instant",
     "geom_key + ts_utc"],
    ["SEGMENT_OBSERVATION", "Speed projected onto a stable road segment, weighted by match "
     "strength", "seg_id + ts_utc"],
    ["FREEFLOW_BASELINE", "Each segment's uncongested reference speed, from its own history",
     "seg_id"],
    ["FORECAST", "Predicted speeds at four horizons, with the instant they extend from",
     "seg_id + anchor_utc"],
    ["GRAPH_EDGE", "Directed adjacency of the line graph used by the models",
     "src + dst"],
], [38 * mm, 76 * mm, 36 * mm], small=8.2)

H2("8.2  Note on identity")
P("The relationship between TILE_ROAD and SEGMENT is the structural core of the design. "
  "Vendor shapes are transient, being re-cut as traffic changes, whereas segments are "
  "permanent. TILE_SEGMENT_MAP is therefore the bridge that converts an unstable "
  "observation stream into a stable time series suitable for learning.")


# ------------------------------------------------------ sequence diagram
H1("9. Sequence Diagram")
P("Interactions for the principal user scenario: a commuter searches for a destination and "
  "requests directions.", lead)

figure(d_sequence(), "Sequence diagram: place search followed by a route request.")

H2("9.1  Explanation")
P("The interaction divides into two phases. In the search phase the dashboard queries the "
  "geocoding endpoint as the user types, subject to a 400-millisecond debounce and a "
  "three-character minimum, because each uncached lookup consumes a request from the same "
  "daily quota as traffic collection. Results are cached on disk, so any given query costs "
  "at most one request in total.")
P("In the routing phase the API delegates to the routing engine, which reads predicted "
  "speeds for every segment, converts them to travel times, weights the road graph "
  "accordingly, and runs a shortest-path search. It then derives turn-by-turn instructions "
  "from bearing changes at each junction. The response carries the path geometry, distance, "
  "predicted duration, the equivalent free-flow duration for comparison, and the ordered "
  "instruction list.")


# ------------------------------------------------------ activity diagram
H1("10. Activity Diagram")
P("The end-to-end operational cycle, from a scheduled poll through to serving forecasts, "
  "including the two decision points that protect data integrity.", lead)

figure(d_activity(), "Activity diagram of the collection and forecasting cycle.")

H2("10.1  The two decision points")
P("<b>Tile completeness.</b> A poll in which fewer than 90 per cent of tiles return "
  "successfully is discarded rather than stored. A partially collected poll is not a "
  "snapshot of the city; it is a snapshot of wherever the network happened to be working, "
  "and recording it unmarked would appear as genuine congestion in the areas that failed.")
P("<b>Sequence continuity.</b> Forecasting requires eight consecutive 15-minute readings. "
  "Where collection has been interrupted, the most recent readings cannot form a valid "
  "input window, and the system retains the previous forecast while marking it stale. This "
  "is a deliberate choice to expose a limitation rather than conceal it: the alternative is "
  "to join readings across a gap and present the result as a confident prediction.")


# ------------------------------------------------------ use case diagram
H1("11. Use Case Diagram")
P("Actors and the functions available to each. Two human actors and two external systems "
  "interact with the platform.", lead)

figure(d_usecase(), "Use case diagram showing human actors, external systems and system "
                    "functions.")

H2("11.1  Actor responsibilities")
table([
    ["Actor", "Type", "Use cases"],
    ["Commuter", "Primary, human",
     "View live congestion; view predicted congestion; plan a route; search for a place; "
     "view turn-by-turn directions; view worst affected roads"],
    ["System Administrator", "Secondary, human",
     "Collect live traffic data; refresh forecasts; train prediction models; monitor "
     "collection status and quota"],
    ["TomTom API", "External system",
     "Supplies live traffic tiles and place search results"],
    ["OpenStreetMap", "External system",
     "Supplies the road network geometry and topology"],
], [34 * mm, 26 * mm, 90 * mm], small=8.2)

H2("11.2  Note on the administrator role")
P("The administrative use cases are automated in normal operation: collection, forecast "
  "refresh and status reporting run as scheduled background processes. The actor is "
  "retained in the model because these functions remain separately invocable, and model "
  "retraining is a deliberate periodic action rather than a continuous one.")

H1("12. Conclusion")
P("The system specified in Section 4 has been implemented in full and operates against live "
  "Hyderabad traffic. All eleven forecasting methods were evaluated under identical "
  "conditions, and the resulting comparison does not support the outcome the project's "
  "title anticipates: at three weeks of collected data, spatial structure contributed no "
  "measurable improvement, and the spatial-only ablations locate the predictive signal in "
  "each segment's own temporal history. That the graph models' training set is the only one "
  "that continues to grow with collection time makes repeating the comparison at greater "
  "data volume the natural next step, and the experimental apparatus for doing so is in "
  "place.")


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    if doc.page > 1:
        canvas.drawString(20 * mm, 12 * mm, "Project Documentation")
        canvas.drawCentredString(105 * mm, 12 * mm, f"{AUTHOR}   |   {ROLL_NO}")
        canvas.drawRightString(190 * mm, 12 * mm, str(doc.page))
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.4)
        canvas.line(20 * mm, 15 * mm, 190 * mm, 15 * mm)
    canvas.restoreState()


doc = BaseDocTemplate(str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                      topMargin=18 * mm, bottomMargin=20 * mm,
                      title="Smart Traffic Prediction and Route Intelligence "
                            "for Hyderabad - Project Documentation",
                      author=f"{AUTHOR} ({ROLL_NO})")
doc.addPageTemplates([PageTemplate(
    id="all", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height,
                            id="f")], onPage=footer)])
doc.build(story)
print(f"wrote {OUT}  ({OUT.stat().st_size/1024:.0f} KB)")
