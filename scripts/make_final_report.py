"""Generate the final project report PDF in the standard academic structure.

Nine chapters with a generated table of contents, five design diagrams, a
flowchart, mathematical formulation, real output screenshots and sample code.

Run:  .venv\\Scripts\\python.exe scripts/make_final_report.py
Writes: Smart_Traffic_Hyderabad_Project_Report.pdf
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
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                ListFlowable, ListItem, PageBreak, PageTemplate,
                                Paragraph, Preformatted, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

import diagrams as dg
import report_figures as rf

AUTHOR = "Sai Hasin Chowdary Gudapati"
ROLL_NO = "24211A6799"
ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "docs" / "screens"
OUT = ROOT / "Smart_Traffic_Hyderabad_Project_Report.pdf"

INK, BODY, MUTED = dg.INK, dg.BODY, dg.MUTED
RULE = colors.HexColor("#d4dae2")
SUNK = colors.HexColor("#eef1f5")
AMBER = dg.AMBER
CONTENT_W = 170 * mm

S = getSampleStyleSheet()
st_title = ParagraphStyle("t", parent=S["Title"], fontName="Times-Bold", fontSize=23,
                          leading=28, textColor=INK, spaceAfter=6)
st_sub = ParagraphStyle("sub", parent=S["Normal"], fontName="Helvetica", fontSize=12,
                        leading=17, textColor=MUTED, alignment=TA_CENTER, spaceAfter=5)
st_ch = ParagraphStyle("ch", parent=S["Heading1"], fontName="Times-Bold", fontSize=17,
                       leading=21, textColor=INK, spaceBefore=4, spaceAfter=10)
st_h2 = ParagraphStyle("h2", parent=S["Heading2"], fontName="Helvetica-Bold",
                       fontSize=11.5, leading=15, textColor=AMBER, spaceBefore=13,
                       spaceAfter=4)
st_h3 = ParagraphStyle("h3", parent=S["Heading3"], fontName="Helvetica-Bold",
                       fontSize=10, leading=13.5, textColor=INK, spaceBefore=10,
                       spaceAfter=3)
st_body = ParagraphStyle("b", parent=S["Normal"], fontName="Helvetica", fontSize=9.7,
                         leading=14.2, textColor=BODY, alignment=TA_JUSTIFY,
                         spaceAfter=7)
st_lead = ParagraphStyle("lead", parent=st_body, fontSize=10.3, leading=15.2,
                         textColor=MUTED, spaceAfter=9)
st_bul = ParagraphStyle("bl", parent=st_body, spaceAfter=3, alignment=0)
st_cap = ParagraphStyle("cap", parent=st_body, fontSize=8.4, leading=11.4,
                        textColor=MUTED, alignment=TA_CENTER, spaceBefore=5,
                        spaceAfter=12)
st_code = ParagraphStyle("code", parent=S["Code"], fontName="Courier", fontSize=7.4,
                         leading=9.6, textColor=INK, backColor=SUNK, borderPadding=7,
                         spaceBefore=4, spaceAfter=9, leftIndent=0)
st_math = ParagraphStyle("math", parent=st_body, fontName="Times-Italic", fontSize=10.5,
                         leading=16, alignment=TA_CENTER, textColor=INK,
                         spaceBefore=6, spaceAfter=8)
st_toc1 = ParagraphStyle("toc1", parent=S["Normal"], fontName="Helvetica-Bold",
                         fontSize=10, leading=17, textColor=INK, spaceBefore=6)
st_toc2 = ParagraphStyle("toc2", parent=S["Normal"], fontName="Helvetica", fontSize=9.3,
                         leading=14.5, textColor=BODY, leftIndent=14)
st_toc3 = ParagraphStyle("toc3", parent=S["Normal"], fontName="Helvetica", fontSize=8.9,
                         leading=13.5, textColor=MUTED, leftIndent=30)

story: list = []
FIG = {"n": 0}


def P(t, s=st_body):
    story.append(Paragraph(t, s))


def CH(num, text):
    story.append(Paragraph(f"{num}. {text}", st_ch))


def H2(num, text):
    story.append(Paragraph(f"{num} {text}", st_h2))


def H3(num, text):
    story.append(Paragraph(f"{num} {text}", st_h3))


def bullets(items):
    story.append(ListFlowable(
        [ListItem(Paragraph(i, st_bul), leftIndent=13, value="circle") for i in items],
        bulletType="bullet", leftIndent=13, bulletFontSize=6, spaceAfter=8))


def numbered(items):
    story.append(ListFlowable(
        [ListItem(Paragraph(i, st_bul), leftIndent=15) for i in items],
        bulletType="1", leftIndent=15, spaceAfter=8))


def code(text, caption=None):
    story.append(Preformatted(text.rstrip(), st_code))
    if caption:
        story.append(Paragraph(caption, st_cap))


def math(expr):
    story.append(Paragraph(expr, st_math))


def figure(drawing, caption):
    FIG["n"] += 1
    story.append(KeepTogether([drawing, Paragraph(
        f"<b>Fig. {FIG['n']}</b> &nbsp; {caption}", st_cap)]))


def screenshot(filename, caption, width=CONTENT_W):
    path = SHOTS / filename
    if not path.exists():
        P(f"<i>[screenshot {filename} not found; run scripts/capture_screens.ps1]</i>")
        return
    from PIL import Image as PILImage
    w, h = PILImage.open(path).size
    img = Image(str(path), width=width, height=width * h / w)
    FIG["n"] += 1
    story.append(KeepTogether([img, Paragraph(
        f"<b>Fig. {FIG['n']}</b> &nbsp; {caption}", st_cap)]))


def table(rows, widths, right=(), header=True, size=8.5):
    data = [[Paragraph(f"<b>{c}</b>" if header and r == 0 else str(c),
                       ParagraphStyle("c", parent=st_body, fontSize=size, leading=11.6,
                                      alignment=2 if (ci in right and r > 0) else 0,
                                      spaceAfter=0))
             for ci, c in enumerate(row)] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    sty = [("VALIGN", (0, 0), (-1, -1), "TOP"),
           ("TOPPADDING", (0, 0), (-1, -1), 4.5),
           ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
           ("LEFTPADDING", (0, 0), (-1, -1), 6),
           ("RIGHTPADDING", (0, 0), (-1, -1), 6),
           ("LINEBELOW", (0, 0), (-1, -2), 0.4, RULE),
           ("BOX", (0, 0), (-1, -1), 0.6, RULE)]
    if header:
        sty += [("BACKGROUND", (0, 0), (-1, 0), SUNK),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, RULE)]
    t.setStyle(TableStyle(sty))
    story.append(t)
    story.append(Spacer(1, 9))


# ======================================================================
#  COVER AND CONTENTS
# ======================================================================
story.append(Spacer(1, 38 * mm))
P("Smart Traffic Prediction and<br/>Route Intelligence for Hyderabad", st_title)
P("A live spatio-temporal forecasting and routing platform", st_sub)
story.append(Spacer(1, 16 * mm))
P(AUTHOR, ParagraphStyle("a", parent=st_sub, fontName="Helvetica-Bold", fontSize=13.5,
                         textColor=INK, spaceAfter=4))
P(f"Roll No. {ROLL_NO}", ParagraphStyle("r", parent=st_sub, fontName="Courier",
                                        fontSize=11.5))
story.append(Spacer(1, 10 * mm))
P("Project Report &middot; August &ndash; September 2026", st_sub)
story.append(PageBreak())

P("TABLE OF CONTENTS", ParagraphStyle("toch", parent=st_ch, alignment=TA_CENTER,
                                      spaceAfter=14))
toc = TableOfContents()
toc.levelStyles = [st_toc1, st_toc2, st_toc3]
story.append(toc)
story.append(PageBreak())

# ======================================================================
#  1. INTRODUCTION
# ======================================================================
CH(1, "INTRODUCTION")

H2("1.1", "Motivation")
P("Hyderabad has grown into one of India's largest metropolitan regions, with the "
  "Hyderabad Metropolitan Development Authority covering roughly 7,200 square kilometres "
  "and the Greater Hyderabad Municipal Corporation core carrying the densest share of "
  "daily traffic. Rapid expansion of the information-technology corridor along "
  "Gachibowli, HITEC City and the Outer Ring Road has concentrated commuting flows onto a "
  "small number of arterial routes, and those arterials now saturate predictably twice a "
  "day.")
P("Congestion is expensive in ways that compound. It lengthens journeys, raises fuel "
  "consumption and vehicular emissions, delays emergency response, and imposes a "
  "cumulative cost on productivity that is borne by every commuter individually and by the "
  "city collectively. Measurements taken during this project show the network-wide median "
  "speed falling from about 30 km/h overnight to 20 km/h during the evening peak, with the "
  "count of severely congested road segments rising from roughly 400 to over 2,400 across "
  "the same period.")
P("Existing navigation services address this well as far as they go, but they answer only "
  "the first of the two questions a traveller actually has. They report conditions as they "
  "are at the moment of asking. A journey across Hyderabad routinely takes 45 to 75 "
  "minutes, and the traffic encountered in the second half of that journey is not the "
  "traffic that was measured at departure. A route chosen on present conditions is "
  "therefore optimal only for the instant it was computed.")
P("The motivation for this project is to close that gap: to build a system that not only "
  "observes the present state of the network but anticipates its near future, and that "
  "uses those predictions to make routing decisions which remain sound for the duration of "
  "the journey rather than only at its start.")

H2("1.2", "Problem Definition")
P("The problem addressed by this project can be stated formally as follows.")
P("<b>Given:</b> a road network represented as a directed graph, a stream of speed "
  "observations obtained from a commercial traffic service that is subject to a hard limit "
  "of 2,500 requests per day, and no historical archive of past conditions;")
P("<b>Construct:</b> a system that maintains a current estimate of traffic speed on every "
  "monitored road segment, produces forecasts of that speed over a one-hour horizon, and "
  "computes minimum-travel-time routes between arbitrary origins and destinations using "
  "predicted rather than observed conditions;")
P("<b>Subject to:</b> the constraint that the entire metropolitan region must be covered "
  "within the request budget, that no historical training data can be purchased or "
  "downloaded, and that the observation source supplies road geometry without any "
  "persistent identifier linking it to a map.")
P("Three sub-problems follow from this statement and each required a distinct solution. "
  "The first is a <i>coverage</i> problem: naive point-by-point querying would require "
  "millions of requests per day. The second is an <i>identity</i> problem: vendor geometry "
  "carries no stable key, and its shapes are re-cut as traffic changes, so observations "
  "cannot be accumulated into a time series without an intermediate matching stage. The "
  "third is a <i>learning</i> problem: forecasting must be performed on a dataset that the "
  "system itself must first collect, one observation at a time.")

H2("1.3", "Objective of Project")
P("The project set out to achieve the following specific objectives.")
numbered([
    "Design and implement a data collection strategy capable of covering a 7,200 square "
    "kilometre region within a free-tier budget of 2,500 API requests per day.",
    "Extract the Hyderabad road network from OpenStreetMap, segment it into units of "
    "comparable length, and construct both the line graph required for spatio-temporal "
    "learning and the junction graph required for shortest-path routing.",
    "Develop a map-matching procedure that associates vendor traffic geometry with road "
    "segments using position and heading, since the two sources share no identifier.",
    "Establish a per-segment free-flow reference speed derived from collected observations "
    "rather than assumed or externally supplied.",
    "Implement and rigorously compare forecasting models spanning trivial baselines, "
    "classical regression, tree ensembles, recurrent neural networks and spatio-temporal "
    "graph neural networks, evaluated on identical held-out data.",
    "Produce segment-level speed forecasts at horizons of 15, 30, 45 and 60 minutes.",
    "Build a routing engine that computes minimum-time paths over predicted travel times "
    "and generates turn-by-turn navigation instructions with vehicle-specific profiles.",
    "Deliver a live, publicly accessible web portal presenting current congestion, "
    "forecast congestion, route planning and network-level statistics.",
])

H2("1.4", "Limitations of Project")
P("The following limitations are inherent to the design or to the data available, and are "
  "stated here rather than deferred to the conclusion.")
bullets([
    "<b>No historical data could be obtained.</b> The traffic service reports only present "
    "conditions. The training record therefore begins on the day collection commenced, and "
    "at the time of writing spans 23 calendar days with 463 usable observation periods.",
    "<b>Collection achieved 47 per cent of the scheduled rate.</b> Because the collector "
    "runs on a personal computer, interruptions from sleep, reboots and network outages "
    "reduced the realised sampling rate. All seven weekdays and 166 of 168 weekday-hour "
    "combinations are covered, but most combinations were observed once or twice rather "
    "than the four or more repetitions needed to separate pattern from noise.",
    "<b>Forecasts require two hours of uninterrupted collection.</b> Eight consecutive "
    "15-minute observations are needed to form a valid model input. Where collection has "
    "been interrupted, the system retains the previous forecast and marks it stale rather "
    "than fabricating one.",
    "<b>Incident causes are not modelled.</b> Accidents, roadworks, weather and public "
    "events influence traffic, and the system observes their effect on speed, but it is "
    "given no explicit knowledge of them and therefore cannot anticipate an incident "
    "before its effect appears.",
    "<b>The motorcycle profile rests on an unvalidated assumption.</b> The data source "
    "reports flow for general traffic. Motorcycles are modelled as recovering half of the "
    "speed lost to congestion; no collected measurement confirms this coefficient.",
    "<b>Coverage is not uniform.</b> Live traffic reaches 75 per cent of extracted road "
    "segments. The remainder, principally minor roads in the outer region, contribute "
    "topology to the graph but carry no observations.",
])

H2("1.5", "Organization of Documentation")
P("The remainder of this document is organised as follows.")
table([
    ["Chapter", "Contents"],
    ["2. Literature Survey", "Evolution of traffic forecasting research, the systems "
     "currently in use, their shortcomings, and the system proposed here in response."],
    ["3. Analysis", "Requirements analysis covering user, software and hardware "
     "requirements; the system architecture; and the algorithms, flowcharts and "
     "mathematical formulation underlying each processing stage."],
    ["4. Design", "The six functional modules, data flow diagrams at context and detailed "
     "level, the entity-relationship model, UML diagrams, and how the modules are "
     "organised in code."],
    ["5. Output Screenshots", "Captured output of the running system with description of "
     "each interface element."],
    ["6. Sample Code", "Representative source listings for the components carrying the "
     "most design significance."],
    ["7. Conclusion", "What was built, what the evaluation showed, and what the results "
     "support."],
    ["8. Future Work", "Extensions identified during development and the reasoning behind "
     "each."],
    ["9. References", "Cited literature and data sources."],
], [38 * mm, 132 * mm])

story.append(PageBreak())

# ======================================================================
#  2. LITERATURE SURVEY
# ======================================================================
CH(2, "LITERATURE SURVEY")

H2("2.1", "Introduction")
P("Short-term traffic forecasting has developed through three broad phases, each "
  "responding to a limitation of the one before it.", st_lead)
P("<b>Statistical time-series modelling</b> dominated early work. Autoregressive "
  "integrated moving average models and Kalman filtering treated each sensor as an "
  "independent univariate series. These methods are interpretable and cheap, but they "
  "assume stationarity that urban traffic does not exhibit, and by construction they "
  "cannot represent the influence of one road upon another.")
P("<b>General machine learning</b> followed, applying support vector regression, k-nearest "
  "neighbours, random forests and gradient boosting to hand-engineered features. These "
  "captured non-linearity well and remain strong baselines. Their limitation is that "
  "spatial relationships must be supplied manually as features rather than learned.")
P("<b>Deep learning on graphs</b> is the current direction. The insight is that a road "
  "network is naturally a graph, and that congestion propagates along it. Beginning with "
  "the diffusion convolutional recurrent network of Li et al. and the spatio-temporal "
  "graph convolutional network of Yu et al., a family of architectures has emerged that "
  "learns temporal dynamics and spatial propagation jointly. These models define the "
  "current state of the art on public benchmarks.")

H2("2.2", "Existing System")
P("Existing provision falls into three categories.")

H3("2.2.1", "Commercial navigation services")
P("Google Maps, TomTom and HERE collect floating-car data from mobile devices and "
  "commercial fleets, and present live traffic with route guidance. Coverage and accuracy "
  "of current conditions are excellent. Some services offer departure-time estimates based "
  "on historical averages for a given day and hour.")

H3("2.2.2", "Public intelligent transport systems")
P("Traffic police and municipal authorities operate camera networks, inductive loop "
  "detectors and adaptive signal control at selected junctions. These provide accurate "
  "measurement at instrumented points and support signal optimisation, but instrumentation "
  "is sparse relative to the network and the data is generally not exposed for wider use.")

H3("2.2.3", "Published research systems")
P("Academic work on DCRNN, STGCN, Graph WaveNet and successors demonstrates strong "
  "forecasting performance on the METR-LA and PEMS-BAY benchmarks, which provide four and "
  "six months respectively of five-minute readings from dense loop-detector arrays in "
  "California. These are research artefacts evaluated offline rather than deployed "
  "systems.")

table([
    ["Reference", "Contribution", "Relation to this work"],
    ["Hochreiter &amp; Schmidhuber (1997)", "Long Short-Term Memory; gated recurrence "
     "addressing vanishing gradients", "Implemented as the principal sequence model; "
     "selected for deployment"],
    ["Cho et al. (2014)", "Gated Recurrent Unit; a simplified gated recurrence",
     "Implemented as an alternative sequence model"],
    ["Vlahogianni et al. (2014)", "Survey of short-term forecasting; identifies weaknesses "
     "in evaluation practice", "Motivated the day-wise held-out protocol and the "
     "changed-segment metric"],
    ["Chen &amp; Guestrin (2016)", "XGBoost; scalable gradient tree boosting",
     "Included as a competitive classical baseline"],
    ["Kipf &amp; Welling (2017)", "Graph Convolutional Networks; first-order spectral "
     "approximation", "Spatial operator within STGCN and a spatial-only ablation"],
    ["Boeing (2017)", "OSMnx; street network retrieval and analysis",
     "Used to extract and simplify the Hyderabad network"],
    ["Li et al. (2018)", "DCRNN; traffic as diffusion on a directed graph with recurrence",
     "Basis for the bidirectional diffusion model implemented here"],
    ["Yu et al. (2018)", "STGCN; alternating temporal and graph convolutions",
     "Implemented directly; closest architecture to this project's aim"],
    ["Veli&ccaron;kovi&cacute; et al. (2018)", "Graph Attention Networks; learned "
     "neighbour weighting", "Implemented with sparse attention as an ablation"],
    ["Wu et al. (2019)", "Graph WaveNet; adaptive adjacency and dilated temporal "
     "convolution", "Informed design; adaptive adjacency identified as future work"],
], [36 * mm, 62 * mm, 72 * mm], size=8.1)

H2("2.3", "Disadvantages of Existing System")
bullets([
    "<b>Reactive rather than predictive routing.</b> Commercial services optimise against "
    "present conditions. On a journey of 45 minutes or more the conditions encountered "
    "later differ materially from those measured at departure, so the chosen route is "
    "optimal only at the instant of computation.",
    "<b>Historical averages are not forecasts.</b> Where prediction is offered it is "
    "typically a average for the day and hour, which cannot respond to conditions "
    "developing on the day itself.",
    "<b>Closed and non-extensible.</b> Commercial systems expose a rendered result, not "
    "the underlying model or data, so they cannot be studied, audited or extended.",
    "<b>Sparse public instrumentation.</b> Loop detectors and cameras cover a small "
    "fraction of the network, and their data is rarely published in a form usable for "
    "research.",
    "<b>Research systems assume data abundance.</b> Published models are trained on months "
    "of dense sensor readings. They do not address the situation where the dataset must be "
    "collected by the system itself under a strict API quota, which is the realistic "
    "condition for a new deployment in a city without existing instrumentation.",
    "<b>Sensor identity is assumed.</b> Benchmarks provide stable sensor identifiers. "
    "Commercial APIs return geometry without identity, and the resulting map-matching "
    "requirement is absent from the published pipelines.",
    "<b>Aggregate evaluation flatters models.</b> Reported errors are averaged over all "
    "sensors and times, the large majority of which are not changing, so a model that "
    "predicts persistence scores well while being useless when conditions shift.",
])

H2("2.4", "Proposed System")
P("The proposed system is an end-to-end platform that collects, predicts and routes, "
  "designed around the constraints the existing systems do not address.", st_lead)
bullets([
    "<b>Tile-based collection.</b> Traffic is obtained through vector flow tiles, where a "
    "single request returns every road within a map tile, reducing city-wide coverage from "
    "millions of daily requests to ninety-one per round.",
    "<b>Variance-proportional sampling.</b> The region is divided into a fine, frequently "
    "sampled core and a coarse, infrequently sampled periphery, spending temporal "
    "resolution where traffic actually varies.",
    "<b>Geometric map matching.</b> Vendor shapes are matched to road segments by position "
    "and heading, supplying the stable identity the data source does not provide.",
    "<b>Empirical free-flow baselines.</b> Each segment's uncongested reference speed is "
    "estimated as a high percentile of its own observations, so congestion is judged "
    "per road rather than against a fixed threshold.",
    "<b>Comparative modelling.</b> Eleven methods across five families are implemented "
    "behind one interface and evaluated identically, including spatial-only ablations that "
    "isolate the contribution of the road network itself.",
    "<b>Predictive routing.</b> Travel times are computed from forecast speeds, so the "
    "recommended path reflects conditions expected during the journey.",
    "<b>Honest evaluation and reporting.</b> Held-out whole days, masked interpolated "
    "values, error reported on segments that actually changed, and forecasts labelled with "
    "their anchor time and age.",
])

story.append(PageBreak())

# ======================================================================
#  3. ANALYSIS
# ======================================================================
CH(3, "ANALYSIS")

H2("3.1", "Introduction")
P("This chapter analyses what the system must do, the resources it requires, the "
  "structure that satisfies those requirements, and the algorithms and mathematics that "
  "implement it.", st_lead)
P("Analysis was driven throughout by a single dominant constraint. The traffic data source "
  "permits 2,500 requests per day, and every subsequent decision, from the choice of API "
  "endpoint through the sampling schedule to the forecast horizon, follows from working "
  "within that limit. A design that ignores it produces a system that functions in "
  "development and fails within hours of deployment.")

H2("3.2", "Software Requirement Specification")

H3("3.2.1", "User Requirements")
P("Requirements are grouped by the actor that holds them.")
table([
    ["ID", "Requirement", "Actor", "Priority"],
    ["UR-01", "View current congestion across the city on a map", "Commuter", "Essential"],
    ["UR-02", "Distinguish congestion severity at a glance", "Commuter", "Essential"],
    ["UR-03", "View predicted congestion at 15, 30, 45 and 60 minutes ahead",
     "Commuter", "Essential"],
    ["UR-04", "Plan a route between two locations", "Commuter", "Essential"],
    ["UR-05", "Enter locations by place or building name, not only coordinates",
     "Commuter", "Essential"],
    ["UR-06", "Receive turn-by-turn directions with distance and time",
     "Commuter", "Essential"],
    ["UR-07", "Select vehicle type and receive an appropriate route",
     "Commuter", "Desirable"],
    ["UR-08", "See which roads are worst affected at present", "Commuter", "Desirable"],
    ["UR-09", "See how old the displayed data is", "Commuter", "Essential"],
    ["UR-10", "Collect traffic data continuously without manual intervention",
     "Administrator", "Essential"],
    ["UR-11", "Monitor collection progress and remaining quota",
     "Administrator", "Essential"],
    ["UR-12", "Retrain forecasting models as data accumulates",
     "Administrator", "Desirable"],
], [16 * mm, 96 * mm, 30 * mm, 28 * mm], size=8.1)

H3("3.2.2", "Software Requirements")
table([
    ["Category", "Software", "Version", "Purpose"],
    ["Operating system", "Windows 11 or Ubuntu 22.04+", "&mdash;",
     "Development and deployment host"],
    ["Language runtime", "Python", "3.12", "All server-side application code"],
    ["Numerical computing", "NumPy, pandas", "2.5, 3.0",
     "Array and tabular data processing"],
    ["Columnar storage", "PyArrow (Parquet)", "25.0", "Compressed observation storage"],
    ["Geospatial", "GeoPandas, Shapely, pyproj, OSMnx", "1.1, 2.1, 3.7, 2.1",
     "Geometry, projection and network extraction"],
    ["Tile decoding", "mapbox-vector-tile, protobuf", "2.2, 6.3",
     "Decoding vendor traffic tiles"],
    ["HTTP client", "httpx, tenacity", "0.28, 9.1",
     "Concurrent API access with retry and backoff"],
    ["Deep learning", "PyTorch", "2.13", "LSTM, GRU, GCN, GAT, STGCN, DCRNN"],
    ["Classical ML", "scikit-learn, XGBoost", "1.4+, 2.0+",
     "Ridge regression, random forest, gradient boosting"],
    ["Graph algorithms", "NetworkX", "3.6", "Graph construction and shortest paths"],
    ["Web framework", "FastAPI, Uvicorn", "0.141, 0.52", "REST API and ASGI server"],
    ["Front end", "Leaflet, HTML5, CSS3, JavaScript", "1.9.4",
     "Interactive map and dashboard"],
    ["Reporting", "ReportLab", "5.0", "Documentation generation"],
    ["External services", "TomTom Traffic and Search APIs; OpenStreetMap", "v4 / v2",
     "Live traffic, geocoding, base map and road network"],
], [30 * mm, 56 * mm, 24 * mm, 60 * mm], size=8.0)

H3("3.2.3", "Hardware Requirements")
table([
    ["Component", "Minimum", "Recommended", "Used in development"],
    ["Processor", "Dual-core x86-64, 2.0 GHz", "Quad-core x86-64",
     "Multi-core x86-64"],
    ["Memory", "8 GB", "16 GB", "16 GB"],
    ["Storage", "10 GB free", "25 GB free", "~600 MB used at 23 days"],
    ["Network", "Broadband, continuous", "Broadband, uninterrupted",
     "Domestic broadband"],
    ["Graphics", "Not required", "Not required", "None; CPU-only training"],
    ["Client device", "Any device with a modern browser", "&mdash;",
     "Desktop and mobile browsers"],
], [28 * mm, 44 * mm, 44 * mm, 54 * mm], size=8.1)
P("Peak memory occurs during map matching, at approximately 1.2 GB. Training is CPU-bound "
  "and requires no accelerator: the deployed model completes training in roughly 24 "
  "minutes on a standard laptop processor. No graphics hardware is used at any stage.")

H2("3.3", "Architecture Diagram and Description")
P("The system is organised into six layers. Each depends only on the layer beneath it, and "
  "communication between layers is through durable files rather than shared memory, so any "
  "stage can be re-run, inspected or replaced independently.", st_lead)
figure(rf.architecture(), "System architecture: six layers from external data sources "
                          "through acquisition, processing and learning to presentation.")
table([
    ["Layer", "Responsibility", "Principal components"],
    ["External Sources", "Supply live traffic, place search and static road geometry",
     "TomTom Traffic and Search APIs; OpenStreetMap"],
    ["Data Acquisition", "Fetch on schedule, validate completeness, persist immutably",
     "Tiered tile collector; road network extractor"],
    ["Data Processing", "Give observations stable identity and regular temporal shape",
     "Conflation; aggregation; free-flow estimation; graph builder"],
    ["Machine Learning", "Learn temporal and spatial structure; emit forecasts",
     "Feature builders; eleven models; production trainer; predictor"],
    ["Application", "Answer questions about current and future network state",
     "REST API; routing engine; geocoder"],
    ["Presentation", "Render network state for a human on any device",
     "Leaflet dashboard; public tunnel"],
], [32 * mm, 56 * mm, 62 * mm], size=8.2)
P("Two properties motivate this separation. First, the acquisition layer is the only "
  "consumer of API quota, so isolating it makes the single scarce resource easy to reason "
  "about and impossible to overspend from elsewhere. Second, because every boundary is a "
  "file rather than a function call, collection continues uninterrupted while models are "
  "retrained, and a failure in one layer does not corrupt the layers below it.")

story.append(PageBreak())

H2("3.4", "Algorithms, Flowcharts and Mathematical Formulas")

H3("3.4.1", "Tile selection")
P("The set of map tiles covering a bounding box at zoom level <i>z</i> is computed by the "
  "Web Mercator transform. For longitude &lambda; in degrees and latitude &phi; in "
  "degrees:")
math("x = &lfloor; (&lambda; + 180) / 360 &times; 2<super>z</super> &rfloor;")
math("y = &lfloor; (1 &minus; asinh(tan &phi;) / &pi;) / 2 &times; 2<super>z</super> &rfloor;")
P("Applying this to the corners of the bounding box yields the inclusive tile range. "
  "At zoom 13 the GHMC core requires 49 tiles and at zoom 11 the HMDA region requires 42.")

H3("3.4.2", "Request budget")
P("The daily request count for a tier polling <i>n</i> tiles is determined by the peak and "
  "off-peak intervals, with <i>T</i><sub>peak</sub> = 540 minutes and "
  "<i>T</i><sub>off</sub> = 900 minutes per day:")
math("R = n &times; ( &lfloor; T<sub>peak</sub> / &Delta;<sub>peak</sub> &rfloor; "
     "+ &lfloor; T<sub>off</sub> / &Delta;<sub>off</sub> &rfloor; )")
P("For the core tier, 49 &times; (540/15 + 900/120) = 49 &times; 43 = 2,107 requests. For "
  "the region tier, 42 &times; (540/180 + 900/180) = 42 &times; 8 = 336. The total of "
  "2,443 lies within the 2,500 limit, and the collector refuses to start if the configured "
  "schedule would exceed it.")

H3("3.4.3", "Map-matching algorithm")
P("Algorithm 1 associates vendor traffic geometry with road segments. It is required "
  "because the two sources share no identifier, and because vendor shapes are re-cut as "
  "traffic changes.")
code("""Algorithm 1: Conflation of vendor geometry onto road segments

Input : tile shapes T, road segments S, distance limit d = 25 m,
        bearing tolerance theta = 30 degrees, sample spacing s = 50 m
Output: mapping M of (shape, segment) -> weight

 1  project T and S to a metric coordinate system (UTM)
 2  for each shape t in T do
 3      for each point p sampled every s metres along t do
 4          b_t  <- local bearing of t at p
 5          seg  <- nearest segment in S to p
 6          if distance(p, seg) > d then continue
 7          b_s  <- local bearing of seg at the projection of p
 8          if not bearing_ok(b_t, b_s, seg.oneway, theta) then continue
 9          record the pair (t, seg)
10      end for
11  end for
12  group recorded pairs; weight each by its number of matched points
13  return M

bearing_ok(a, b, oneway, theta):
    gap <- |((a - b + 180) mod 360) - 180|
    return gap <= theta  or  (not oneway and gap >= 180 - theta)""",
     "Algorithm 1. The bearing test prevents the two carriageways of a divided highway, "
     "typically 20 m apart and antiparallel, from being matched to one another.")

figure(rf.flowchart(), "Flowchart of the map-matching algorithm, showing the two "
                       "rejection paths that preserve match quality.")

H3("3.4.4", "Congestion and free-flow speed")
P("Free-flow speed for segment <i>i</i> is the 95th percentile of that segment's own "
  "observed speeds, excluding closures and stationary readings:")
math("v<sub>i</sub><super>free</super> = P<sub>95</sub> { v<sub>i</sub>(t) : "
     "v<sub>i</sub>(t) &gt; 0, t &isin; H<sub>i</sub> }")
P("where <i>H<sub>i</sub></i> is the set of times at which segment <i>i</i> was observed. "
  "The congestion ratio follows directly:")
math("r<sub>i</sub>(t) = v<sub>i</sub>(t) / v<sub>i</sub><super>free</super>")
P("A segment is classified as slow when <i>r</i> &lt; 0.8, congested when <i>r</i> &lt; "
  "0.6 and severely congested when <i>r</i> &lt; 0.4. Expressing congestion as a ratio "
  "rather than an absolute speed is what allows a service road at 25 km/h and an "
  "expressway at 25 km/h to be classified correctly and differently.")

H3("3.4.5", "Aggregation and feature construction")
P("Observations are projected onto segments by a weighted mean, where <i>w</i><sub>k</sub> "
  "is the match weight of vendor shape <i>k</i> on segment <i>i</i>:")
math("v<sub>i</sub>(t) = ( &Sigma;<sub>k</sub> w<sub>k</sub> v<sub>k</sub>(t) ) / "
     "( &Sigma;<sub>k</sub> w<sub>k</sub> )")
P("Time of day and day of week are encoded cyclically so that adjacent times remain "
  "adjacent numerically, with <i>m</i> the minute of day and <i>d</i> the day index:")
math("&phi;<sub>1</sub> = sin(2&pi;m / 1440),&nbsp;&nbsp; &phi;<sub>2</sub> = "
     "cos(2&pi;m / 1440),&nbsp;&nbsp; &phi;<sub>3</sub> = sin(2&pi;d / 7),"
     "&nbsp;&nbsp; &phi;<sub>4</sub> = cos(2&pi;d / 7)")
P("Each segment is standardised against its own training-split statistics, so that roads "
  "of different characteristic speed contribute comparably to the loss:")
math("z<sub>i</sub>(t) = ( v<sub>i</sub>(t) &minus; &mu;<sub>i</sub> ) / "
     "&sigma;<sub>i</sub>")

H3("3.4.6", "Forecasting models")
P("The sequence models process a window of <i>W</i> = 8 observations. The LSTM cell "
  "computes, for input <i>x</i><sub>t</sub> and hidden state <i>h</i><sub>t-1</sub>:")
math("f<sub>t</sub> = &sigma;(W<sub>f</sub> [h<sub>t-1</sub>, x<sub>t</sub>] + "
     "b<sub>f</sub>),&nbsp;&nbsp; i<sub>t</sub> = &sigma;(W<sub>i</sub> "
     "[h<sub>t-1</sub>, x<sub>t</sub>] + b<sub>i</sub>)")
math("o<sub>t</sub> = &sigma;(W<sub>o</sub> [h<sub>t-1</sub>, x<sub>t</sub>] + "
     "b<sub>o</sub>),&nbsp;&nbsp; c&#771;<sub>t</sub> = tanh(W<sub>c</sub> "
     "[h<sub>t-1</sub>, x<sub>t</sub>] + b<sub>c</sub>)")
math("c<sub>t</sub> = f<sub>t</sub> &odot; c<sub>t-1</sub> + i<sub>t</sub> &odot; "
     "c&#771;<sub>t</sub>,&nbsp;&nbsp; h<sub>t</sub> = o<sub>t</sub> &odot; "
     "tanh(c<sub>t</sub>)")
P("The graph models operate on a random-walk normalised adjacency with self-loops, "
  "computed in both the forward and reverse directions because congestion propagates "
  "backwards from a bottleneck more strongly than forwards:")
math("A&#770; = D<super>&minus;1</super> (A + I)")
P("Diffusion convolution then aggregates over <i>K</i> hops in each direction:")
math("H&#8242; = &Sigma;<sub>k=0..K</sub> ( A&#770;<sub>fwd</sub><super>k</super> H "
     "W<sub>k</sub> + A&#770;<sub>bwd</sub><super>k</super> H V<sub>k</sub> )")
P("The graph convolution used within STGCN applies the symmetric normalisation of Kipf "
  "and Welling:")
math("H&#8242; = &sigma;( D&#771;<super>&minus;1/2</super> A&#771; "
     "D&#771;<super>&minus;1/2</super> H W )")

H3("3.4.7", "Loss function and evaluation metrics")
P("Training minimises mean squared error over observed targets only. The mask "
  "<i>m</i><sub>i,h</sub> is one where a genuine observation exists and zero where the "
  "value was interpolated, so the model is never rewarded for reproducing its own gap "
  "filling:")
math("L = ( &Sigma;<sub>i,h</sub> m<sub>i,h</sub> ( y&#770;<sub>i,h</sub> &minus; "
     "y<sub>i,h</sub> )<super>2</super> ) / ( &Sigma;<sub>i,h</sub> m<sub>i,h</sub> )")
P("Reported metrics, computed in km/h after inverting the per-segment standardisation:")
math("MAE = (1/N) &Sigma; | y&#770; &minus; y |")
math("RMSE = &radic;( (1/N) &Sigma; ( y&#770; &minus; y )<super>2</super> )")
math("MAPE = (100/N) &Sigma; | y&#770; &minus; y | / max(| y |, 1)")
P("Metrics are additionally reported on the subset of predictions where the true speed "
  "changed by more than 2 km/h over the horizon. This distinction is essential: the median "
  "speed change over one hour is 0.00 km/h, so an average across all predictions largely "
  "measures how faithfully a model reproduces the absence of change.")

H3("3.4.8", "Routing")
P("Travel time on segment <i>e</i> of length <i>L<sub>e</sub></i> metres at predicted "
  "speed <i>v<sub>e</sub></i> km/h is:")
math("&tau;<sub>e</sub> = 3.6 L<sub>e</sub> / max(v<sub>e</sub>, v<sub>min</sub>)")
P("with <i>v<sub>min</sub></i> = 5 km/h so that a jammed or closed road is heavily "
  "penalised but never renders a destination unreachable. The recommended route is the "
  "path <i>P</i> minimising total predicted travel time, found by Dijkstra's algorithm "
  "over the junction graph:")
math("P* = arg min<sub>P</sub> &Sigma;<sub>e &isin; P</sub> &tau;<sub>e</sub>")
P("Turn instructions are derived from the change in compass bearing at each junction. For "
  "incoming bearing <i>b</i><sub>in</sub> and outgoing bearing <i>b</i><sub>out</sub>:")
math("&delta; = ((b<sub>out</sub> &minus; b<sub>in</sub> + 540) mod 360) &minus; 180")
P("The signed angle &delta; is classified into continue, bear, turn, sharp turn or "
  "U-turn, with the sign giving left or right.")

story.append(PageBreak())

# ======================================================================
#  4. DESIGN
# ======================================================================
CH(4, "DESIGN")

H2("4.1", "Modules Introduction")
P("The system comprises six functional modules. Each owns a distinct stage of the pipeline "
  "and communicates with its neighbours through files on disk.", st_lead)
table([
    ["Module", "Function", "Principal output"],
    ["M1 &mdash; Data Acquisition", "Poll traffic tiles on a tiered schedule; extract the "
     "road network from OpenStreetMap", "Raw observations; road segments"],
    ["M2 &mdash; Conflation", "Match vendor geometry to road segments by position and "
     "heading", "Shape-to-segment mapping"],
    ["M3 &mdash; Aggregation", "Project observations onto segments and bin onto a regular "
     "15-minute grid; estimate free-flow baselines", "Speed matrix; free-flow baselines"],
    ["M4 &mdash; Modelling", "Construct supervised windows; train and evaluate eleven "
     "models; produce forecasts", "Trained model; forecasts at four horizons"],
    ["M5 &mdash; Routing", "Weight the junction graph by predicted travel time; find "
     "shortest paths; generate directions", "Route geometry and instruction list"],
    ["M6 &mdash; Presentation", "Serve congestion, forecasts, routes and statistics; "
     "render the dashboard", "REST API; web portal"],
], [38 * mm, 78 * mm, 54 * mm], size=8.2)

H2("4.2", "DFD / ER / UML Diagrams")

H3("4.2.1", "Data Flow Diagram (DFD)")
P("The context diagram shows the system as a single process with its external entities.")
figure(rf.dfd_level0(), "Level 0 data flow diagram (context diagram).")
P("Decomposing that single process gives the level 1 diagram, in which the six modules "
  "appear as numbered processes and the intermediate results as data stores D1 to D5.")
figure(rf.dfd_level1(), "Level 1 data flow diagram showing the six processes and five "
                        "data stores.")
table([
    ["Store", "Contents", "Written by", "Read by"],
    ["D1", "Raw observations keyed by vendor shape", "1.0 Collect Traffic",
     "3.0 Match and Aggregate"],
    ["D2", "Road segments and geometry", "2.0 Extract Network",
     "3.0, 5.0"],
    ["D3", "Speed matrix on a regular time grid", "3.0 Match and Aggregate",
     "4.0 Train and Forecast"],
    ["D4", "Forecasts at four horizons", "4.0 Train and Forecast", "5.0, 6.0"],
    ["D5", "Road graph and adjacency", "2.0 Extract Network", "5.0 Plan Route"],
], [16 * mm, 62 * mm, 46 * mm, 46 * mm], size=8.1)

H3("4.2.2", "Entity-Relationship Diagram (ERD)")
P("The persistent data model. Entities are stored as columnar Parquet files rather than "
  "in a relational database; keys and referential integrity are enforced by the processing "
  "code.")
figure(rf.erd(), "Entity-relationship diagram of the persistent data model.")
table([
    ["Entity", "Description", "Key"],
    ["SEGMENT", "A stretch of road up to 800 m derived from OpenStreetMap", "seg_id"],
    ["TILE_ROAD", "A vendor road shape, identified by a hash of its geometry", "geom_key"],
    ["TILE_SEGMENT_MAP", "Map-matching result with match strength",
     "geom_key + seg_id"],
    ["RAW_OBSERVATION", "One speed reading for one vendor shape at one instant",
     "geom_key + ts_utc"],
    ["SEGMENT_OBSERVATION", "Speed projected onto a stable segment", "seg_id + ts_utc"],
    ["FREEFLOW_BASELINE", "Uncongested reference speed per segment", "seg_id"],
    ["FORECAST", "Predicted speeds at four horizons with anchor time",
     "seg_id + anchor_utc"],
    ["GRAPH_EDGE", "Directed adjacency of the line graph", "src + dst"],
], [38 * mm, 82 * mm, 50 * mm], size=8.2)
P("The relationship between TILE_ROAD and SEGMENT is the structural core of the design. "
  "Vendor shapes are transient, being re-cut as traffic changes, whereas segments are "
  "permanent. TILE_SEGMENT_MAP is the bridge that converts an unstable observation stream "
  "into a stable time series suitable for learning.")

H3("4.2.3", "UML Diagrams")
P("<b>Use case diagram.</b> Two human actors and two external systems interact with the "
  "platform.")
figure(rf.use_case(), "Use case diagram showing actors, external systems and system "
                      "functions.")
P("<b>Sequence diagram.</b> The principal user scenario: searching for a destination and "
  "requesting directions.")
figure(rf.sequence(), "Sequence diagram for place search followed by a route request.")
P("<b>Activity diagram.</b> The operational cycle from a scheduled poll through to serving "
  "forecasts, including the two decision points that protect data integrity.")
figure(rf.activity(), "Activity diagram of the collection and forecasting cycle.")
P("The two decisions are deliberate safeguards. A poll returning fewer than 90 per cent of "
  "its tiles is discarded, because a partial poll is not a snapshot of the city but a "
  "snapshot of wherever the network happened to be working. A forecast requires eight "
  "consecutive observations; where collection has been interrupted the previous forecast "
  "is retained and marked stale rather than a new one being constructed across a gap.")

H2("4.3", "Module Design and Organization")
P("The implementation comprises 39 Python modules totalling roughly 4,000 lines, organised "
  "by pipeline stage.")
table([
    ["Package", "Modules", "Responsibility"],
    ["src/data", "tile_collector, tomtom_tiles, tiles, schedule, road_network, conflate, "
     "aggregate, freeflow, current, budget, status",
     "Acquisition, matching, aggregation and monitoring"],
    ["src/graph", "build_graph", "Line-graph construction with one-way awareness"],
    ["src/features", "dataset, graph_dataset",
     "Supervised window construction for sequence and graph models"],
    ["src/models", "lstm, stgnn, graph_models, classical, train, train_stgnn, benchmark, "
     "production, predict",
     "All eleven models, comparison harness, deployment and inference"],
    ["src/routing", "router, places", "Travel-time routing, directions and geocoding"],
    ["src/api", "main, static/index.html", "REST API and dashboard"],
    ["src/viz", "congestion_map", "Standalone map rendering"],
    ["scripts", "start_all, stop_all, refresh, capture_screens, make_report",
     "Operation and reporting"],
], [26 * mm, 62 * mm, 82 * mm], size=8.0)
P("Two organising principles govern the design. Each module is executable independently as "
  "<font face='Courier' size='8'>python -m src.&lt;package&gt;.&lt;module&gt;</font>, so "
  "any stage can be run, inspected or re-run in isolation. And every inter-module boundary "
  "is a file rather than a function call, which is what allows collection to continue "
  "uninterrupted while models are being retrained.")

story.append(PageBreak())

# ======================================================================
#  5. OUTPUT SCREENSHOTS
# ======================================================================
CH(5, "OUTPUT SCREENSHOTS AND DESCRIPTION")
P("The following screenshots were captured from the running system against live Hyderabad "
  "traffic data.", st_lead)

screenshot("01_dashboard.png",
           "Main dashboard showing live congestion across the GHMC core.")
P("<b>Description.</b> The left panel carries the header with a status indicator, the "
  "number of collection polls and the age of the displayed data; the route planner with "
  "origin and destination fields, a swap control and vehicle selection; network statistics "
  "showing live segment count, median speed and counts of congested and severely congested "
  "segments; a sparkline of median speed across recent polls; layer controls for area and "
  "forecast horizon; and a ranked list of the worst affected roads. The map shows every "
  "monitored segment coloured by congestion ratio, with green indicating free flow through "
  "to red for severe congestion. Hovering a road reveals its current speed, free-flow "
  "speed and ratio; clicking opens its forecast.")

screenshot("02_forecast.png",
           "Predicted congestion 15 minutes ahead, on the same colour scale as live data.")
P("<b>Description.</b> Selecting a forecast horizon replaces the live layer with predicted "
  "congestion for that horizon, drawn on the identical colour scale so the two are "
  "directly comparable. The caption beneath the control states the exact time the forecast "
  "is for and the time it extends from, both in Indian Standard Time. Where collection has "
  "been interrupted and the forecast is older than 90 minutes, this caption turns amber "
  "and states the age explicitly, so a stale prediction is never presented with the "
  "appearance of a current one.")

screenshot("03_route.png",
           "Route from Bachupally to Charminar with turn-by-turn directions.")
P("<b>Description.</b> Requesting a route replaces the planner with a directions panel. "
  "The summary gives predicted journey time and distance, the principal road, and status "
  "chips reporting the number of segments, the delay relative to free-flow conditions and "
  "any saving achieved by traffic-aware routing over the conventional route. Beneath it, "
  "each instruction carries a manoeuvre icon, the road name, and the distance and time for "
  "that step. Selecting an instruction moves the map to that manoeuvre and highlights it. "
  "The route itself is drawn in blue over the congestion layer, with markers at origin and "
  "destination.")

story.append(PageBreak())

# ======================================================================
#  6. SAMPLE CODE
# ======================================================================
CH(6, "SAMPLE CODE")
P("Representative listings for the components carrying the greatest design significance. "
  "Each is reproduced from the working implementation.", st_lead)

H2("6.1", "Tile collection with completeness validation")
code('''async def fetch_many(self, tiles: list[Tile], style: str = "absolute"
                     ) -> tuple[list[RoadFeature], int, int]:
    """Returns (features, tiles_fetched_ok, tiles_requested)."""
    results = await asyncio.gather(*(self.fetch_and_decode(t, style) for t in tiles))
    ok = [r for r in results if r is not None]
    return [f for chunk in ok for f in chunk], len(ok), len(tiles)


async def poll_tier(client: FlowTileClient, tier: Tier) -> tuple[int, int, int]:
    min_success = CONFIG["collection"].get("min_tile_success", 0.9)
    style = CONFIG["tomtom"]["tiles"]["style"]

    tiles = tier_tiles(tier)
    feats, ok, total = await client.fetch_many(tiles, style=style)

    # Check tile success FIRST. A total outage returns no features at all, and
    # an early "nothing to do" return would report it as a successful poll of
    # zero roads -- never counting as a failure.
    frac = ok / max(1, total)
    if frac < min_success:
        raise PartialPoll(f"only {ok}/{total} tiles fetched ({frac:.0%})")''',
     "Listing 1. Distinguishing a failed tile from an empty one is what prevents a "
     "partially collected poll being recorded as genuine congestion.")

H2("6.2", "Bearing-constrained map matching")
code('''def bearing_ok(tile_brg: float, seg_brg: float, oneway: bool, tol: float) -> bool:
    """Two-way segments carry traffic both ways, so an antiparallel match is
    legitimate there but not on a one-way carriageway."""
    gap = _angle_gap(tile_brg, seg_brg)
    return gap <= tol or (not oneway and gap >= 180.0 - tol)


joined = gpd.sjoin_nearest(
    samples, segs_m[["seg_id", "oneway", "_brg", "geometry"]],
    how="inner", max_distance=max_offset, distance_col="_dist")

keep = [bearing_ok(t, s, bool(o), tol)
        for t, s, o in zip(joined["_tile_brg"], joined["_brg"], joined["oneway"])]
joined = joined[pd.Series(keep, index=joined.index)]''',
     "Listing 2. Divided carriageways lie roughly 20 m apart and run antiparallel; "
     "without the heading test they are routinely matched to one another.")

H2("6.3", "Masked loss for partially observed targets")
code('''def masked_mse(pred: torch.Tensor, target: torch.Tensor,
               mask: torch.Tensor) -> torch.Tensor:
    """MSE over observed targets only."""
    m = mask.float()
    denom = m.sum()
    if denom == 0:
        return pred.sum() * 0.0
    # Unobserved targets are NaN, and NaN * 0 is NaN -- zeroing them by mask
    # alone still poisons the sum. Neutralise them before weighting.
    safe = torch.nan_to_num(target, nan=0.0)
    return (((pred - safe) ** 2) * m).sum() / denom''',
     "Listing 3. Masking alone is insufficient because NaN multiplied by zero remains "
     "NaN; the targets must be neutralised before weighting.")

H2("6.4", "Bidirectional diffusion convolution")
code('''class DiffusionConv(nn.Module):
    """H' = sum_k (A_fwd^k H W_k + A_bwd^k H V_k)."""

    def __init__(self, in_dim: int, out_dim: int, k_hops: int = 2) -> None:
        super().__init__()
        self.k = k_hops
        self.lin = nn.Linear(in_dim * (2 * k_hops + 1), out_dim)

    def forward(self, x, a_fwd, a_bwd):
        supports = [x]
        h = x
        for _ in range(self.k):
            h = _spmm(a_fwd, h)
            supports.append(h)
        h = x
        for _ in range(self.k):
            h = _spmm(a_bwd, h)
            supports.append(h)
        return self.lin(torch.cat(supports, dim=-1))''',
     "Listing 4. Diffusion runs in both directions because congestion propagates backwards "
     "from a bottleneck more strongly than it propagates forwards.")

H2("6.5", "Window continuity enforcement")
code('''# A window belongs to a split only if every bin it touches carries that
# split's label, AND the bins are actually consecutive in time.
#
# Without the time check a "window" can stitch last night's peak onto this
# morning and present it as consecutive 15-minute steps. Measured before the
# check existed: 0 of 414 windows were contiguous, gaps up to 141 hours.
span = args.window + args.horizon
max_gap_s = (cfg["max_gap_bins"] + 1) * CONFIG["processing"]["resample_min"] * 60

def starts(label: int) -> np.ndarray:
    out = []
    for s in range(T - span + 1):
        if not (labels[s:s + span] == label).all():
            continue
        if (np.diff(ts_epoch[s:s + span]) > max_gap_s).any():
            continue
        out.append(s)
    return np.array(out, dtype=int)''',
     "Listing 5. Empty periods are removed before windowing, so adjacent matrix rows are "
     "not necessarily adjacent in time.")

H2("6.6", "Travel-time graph construction")
code('''def build_graph(segs: pd.DataFrame, speeds: pd.Series) -> nx.DiGraph:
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
    return G''',
     "Listing 6. Edges are weighted by travel time rather than distance, which is what "
     "makes the recommended route respond to traffic.")

story.append(PageBreak())

# ======================================================================
#  7. CONCLUSION
# ======================================================================
CH(7, "CONCLUSION")
P("The system specified in Chapter 4 has been implemented in full and operates against "
  "live Hyderabad traffic. All nine objectives stated in Section 1.3 were met.", st_lead)

table([
    ["Measure", "Achieved"],
    ["Road segments monitored", "16,242"],
    ["Region covered", "HMDA, approximately 7,200 km&sup2;"],
    ["Daily API requests used", "2,443 of a 2,500 limit"],
    ["Collection period", "23 days, 473 polls, 463 observation periods"],
    ["Weekday coverage", "7 of 7; 166 of 168 weekday-hour combinations"],
    ["Map-matching accuracy", "75% of segments matched at 3.0 m mean offset"],
    ["Free-flow baseline coverage", "97% of segments"],
    ["Forecast horizons", "15, 30, 45 and 60 minutes"],
    ["Models implemented and compared", "11"],
    ["Deployed model held-out error", "2.70 km/h overall; 4.15 km/h on changing segments"],
    ["Implementation size", "39 Python modules, approximately 4,000 lines"],
], [76 * mm, 94 * mm], size=8.4)

H2("7.1", "Evaluation outcome")
P("Ranked by error on the 34 per cent of predictions where speed genuinely changed, the "
  "leading five methods were separated by 0.08 km/h, which on 31 held-out windows is not a "
  "distinguishable difference. The LSTM led nominally at 4.16 km/h, followed by GRU at "
  "4.18, STGCN at 4.20, XGBoost at 4.21 and random forest at 4.24. Persistence, which "
  "predicts no change, scored 2.39 km/h across all predictions but 6.79 km/h on those that "
  "changed, the worst of all eleven.")

H2("7.2", "What the results support")
P("The conclusion this project's title anticipates, that a spatio-temporal graph neural "
  "network outperforms classical methods, is not supported by the evidence at three weeks "
  "of collected data. STGCN matched the LSTM while requiring three times the training "
  "time, and gradient-boosted trees reached within 1.2 per cent of the best result in nine "
  "seconds against the LSTM's 1,333 seconds.")
P("The spatial-only ablations explain why. GCN and GAT, which use the road network but no "
  "temporal history, scored 4.47 and 4.52 km/h respectively, at or below the "
  "historical-average baseline of 4.80. This locates the predictive signal precisely: at "
  "this data volume it resides almost entirely in each segment's own recent history rather "
  "than in its network neighbours.")
P("This is a stronger position than confirming the expected result, because the ablations "
  "establish it experimentally rather than asserting it. It should not be read as evidence "
  "that graph models are unsuitable for traffic forecasting; the published literature "
  "demonstrates otherwise given months of dense data. It is evidence about the data volume "
  "at which the graph begins to contribute, which the literature does not address and "
  "which matters for any new deployment in a city without existing instrumentation.")

H2("7.3", "Engineering outcomes")
P("Four defects were identified and corrected during development, each of which would have "
  "produced a system that trained without error, reported plausible metrics and was "
  "nonetheless invalid. Vendor tile geometry was mirrored within each tile, reducing "
  "matching from a possible 75 per cent to 12; no training window was continuous in time, "
  "with gaps up to 141 hours presented to the model as consecutive steps; the evaluation "
  "split covered a single time of day, making time-of-day features extrapolation; and "
  "free-flow baselines drawn from the vendor omitted 38 per cent of the network. Their "
  "detection is recorded in this report because identifying them was a substantive part of "
  "the work.")

# ======================================================================
#  8. FUTURE WORK
# ======================================================================
CH(8, "FUTURE WORK")

H2("8.1", "Extended collection and re-evaluation")
P("The single most valuable next step is continued collection. The graph models are the "
  "only family whose training set grows with time rather than with segment count: STGCN "
  "consumes all 7,163 segments within a single training example and therefore had 291 "
  "examples where the LSTM had 345,058. Repeating the comparison at four weeks, and again "
  "at three months, would establish the data volume at which spatial structure begins to "
  "contribute. The experimental apparatus for this is complete and requires only time.")

H2("8.2", "Adaptive adjacency")
P("The current graph is derived from physical road connectivity. Graph WaveNet demonstrates "
  "that learning an adjacency matrix from data can capture influences that physical "
  "adjacency misses, such as parallel corridors that substitute for one another. Adding a "
  "learned adjacency alongside the physical one is a natural extension.")

H2("8.3", "Incorporating external signals")
P("Rainfall, public holidays, cricket fixtures at the Rajiv Gandhi International Stadium "
  "and large public events measurably affect traffic. The system currently observes their "
  "effect but has no knowledge of their cause, and therefore cannot anticipate them. "
  "Adding weather and calendar features would allow the model to respond before the effect "
  "appears in speed data.")

H2("8.4", "Validating the motorcycle profile")
P("Motorcycles constitute a large share of Hyderabad traffic and are modelled here with an "
  "assumed coefficient. Collecting a modest set of GPS traces from motorcycle journeys "
  "would allow that coefficient to be estimated rather than assumed, and the same approach "
  "would extend to auto-rickshaws, which are not currently modelled at all.")

H2("8.5", "Longer horizons and uncertainty")
P("Forecasts currently extend to one hour. Extending to two or three hours would support "
  "departure-time planning as well as route planning. Equally valuable would be predicting "
  "an interval rather than a point: a driver benefits from knowing whether a 40-minute "
  "estimate is reliable or could plausibly be 60.")

H2("8.6", "Coverage and deployment")
P("Live traffic reaches 75 per cent of extracted segments; the remainder are minor roads "
  "in the outer region. A higher zoom level for selected corridors would improve this at "
  "proportional quota cost. Separately, migrating collection to an always-available host "
  "would remove the interruptions that currently reduce the realised sampling rate to 47 "
  "per cent of schedule, which would improve every downstream result without any change to "
  "the models.")

# ======================================================================
#  9. REFERENCES
# ======================================================================
CH(9, "REFERENCES AND CITATIONS")

P("<b>Literature</b>", st_h3)
numbered([
    "Hochreiter, S. and Schmidhuber, J. (1997). Long Short-Term Memory. "
    "<i>Neural Computation</i>, 9(8), pp. 1735&ndash;1780.",
    "Cho, K., van Merri&euml;nboer, B., Gulcehre, C., Bahdanau, D., Bougares, F., "
    "Schwenk, H. and Bengio, Y. (2014). Learning Phrase Representations using RNN "
    "Encoder&ndash;Decoder for Statistical Machine Translation. "
    "<i>Proceedings of EMNLP 2014</i>, pp. 1724&ndash;1734.",
    "Vlahogianni, E. I., Karlaftis, M. G. and Golias, J. C. (2014). Short-term traffic "
    "forecasting: Where we are and where we're going. <i>Transportation Research Part C</i>, "
    "43, pp. 3&ndash;19.",
    "Chen, T. and Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. "
    "<i>Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery "
    "and Data Mining</i>, pp. 785&ndash;794.",
    "Kipf, T. N. and Welling, M. (2017). Semi-Supervised Classification with Graph "
    "Convolutional Networks. <i>International Conference on Learning Representations "
    "(ICLR)</i>.",
    "Boeing, G. (2017). OSMnx: New methods for acquiring, constructing, analyzing, and "
    "visualizing complex street networks. <i>Computers, Environment and Urban Systems</i>, "
    "65, pp. 126&ndash;139.",
    "Li, Y., Yu, R., Shahabi, C. and Liu, Y. (2018). Diffusion Convolutional Recurrent "
    "Neural Network: Data-Driven Traffic Forecasting. <i>International Conference on "
    "Learning Representations (ICLR)</i>.",
    "Yu, B., Yin, H. and Zhu, Z. (2018). Spatio-Temporal Graph Convolutional Networks: A "
    "Deep Learning Framework for Traffic Forecasting. <i>Proceedings of the 27th "
    "International Joint Conference on Artificial Intelligence (IJCAI)</i>, "
    "pp. 3634&ndash;3640.",
    "Veli&ccaron;kovi&cacute;, P., Cucurull, G., Casanova, A., Romero, A., Li&ograve;, P. "
    "and Bengio, Y. (2018). Graph Attention Networks. <i>International Conference on "
    "Learning Representations (ICLR)</i>.",
    "Wu, Z., Pan, S., Long, G., Jiang, J. and Zhang, C. (2019). Graph WaveNet for Deep "
    "Spatial-Temporal Graph Modeling. <i>Proceedings of the 28th International Joint "
    "Conference on Artificial Intelligence (IJCAI)</i>, pp. 1907&ndash;1913.",
])

P("<b>Data sources and technical documentation</b>", st_h3)
numbered([
    "TomTom International BV. <i>Traffic API: Vector Flow Tiles</i>. "
    "https://developer.tomtom.com/traffic-api/documentation/traffic-flow/vector-flow-tiles",
    "TomTom International BV. <i>Search API: Fuzzy Search</i>. "
    "https://developer.tomtom.com/search-api/documentation/search-service/search",
    "OpenStreetMap contributors (2026). <i>OpenStreetMap</i>. "
    "https://www.openstreetmap.org &mdash; data available under the Open Database Licence.",
    "Mapbox. <i>Vector Tile Specification</i>. "
    "https://github.com/mapbox/vector-tile-spec",
    "Paszke, A. et al. (2019). PyTorch: An Imperative Style, High-Performance Deep "
    "Learning Library. <i>Advances in Neural Information Processing Systems 32</i>.",
    "Pedregosa, F. et al. (2011). Scikit-learn: Machine Learning in Python. "
    "<i>Journal of Machine Learning Research</i>, 12, pp. 2825&ndash;2830.",
    "Hagberg, A. A., Schult, D. A. and Swart, P. J. (2008). Exploring Network Structure, "
    "Dynamics, and Function using NetworkX. <i>Proceedings of the 7th Python in Science "
    "Conference</i>, pp. 11&ndash;15.",
    "Ram&iacute;rez, S. <i>FastAPI</i>. https://fastapi.tiangolo.com",
    "Agafonkin, V. <i>Leaflet: an open-source JavaScript library for mobile-friendly "
    "interactive maps</i>. https://leafletjs.com",
])

P("<b>Data attribution</b>", st_h3)
P("Traffic data &copy; TomTom International BV, used under free-tier developer terms. Road "
  "network and base map data &copy; OpenStreetMap contributors, available under the Open "
  "Database Licence (ODbL).")


# ======================================================================
#  BUILD
# ======================================================================
class ReportDoc(BaseDocTemplate):
    """Notifies the table of contents as headings are laid out."""

    def afterFlowable(self, flowable):
        if not isinstance(flowable, Paragraph):
            return
        style = flowable.style.name
        text = flowable.getPlainText()
        if style == "ch" and text.upper() != "TABLE OF CONTENTS":
            self.notify("TOCEntry", (0, text, self.page))
        elif style == "h2":
            self.notify("TOCEntry", (1, text, self.page))
        elif style == "h3":
            self.notify("TOCEntry", (2, text, self.page))


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    if doc.page > 1:
        canvas.drawString(20 * mm, 12 * mm, "Smart Traffic Prediction and Route "
                                            "Intelligence for Hyderabad")
        canvas.drawCentredString(105 * mm, 12 * mm, f"{AUTHOR}   |   {ROLL_NO}")
        canvas.drawRightString(190 * mm, 12 * mm, str(doc.page))
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.4)
        canvas.line(20 * mm, 15 * mm, 190 * mm, 15 * mm)
    canvas.restoreState()


doc = ReportDoc(str(OUT), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                topMargin=18 * mm, bottomMargin=20 * mm,
                title="Smart Traffic Prediction and Route Intelligence for Hyderabad",
                author=f"{AUTHOR} ({ROLL_NO})",
                subject="Project Report, August-September 2026")
doc.addPageTemplates([PageTemplate(
    id="all", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height,
                            id="f")], onPage=footer)])
doc.multiBuild(story)
print(f"wrote {OUT}  ({OUT.stat().st_size/1024:.0f} KB)")
