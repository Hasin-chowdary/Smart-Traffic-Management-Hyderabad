"""Generate the project report as a PDF.

Written for a reader with no background in traffic engineering, machine
learning or programming: every term is explained where it first appears.

Run:  python scripts/make_report.py
Writes: Smart_Traffic_Hyderabad_Report.pdf
"""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, ListFlowable,
                                ListItem, PageBreak, PageTemplate, Paragraph,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Smart_Traffic_Hyderabad_Report.pdf"

INK   = colors.HexColor("#131820")
BODY  = colors.HexColor("#2f3742")
MUTED = colors.HexColor("#5c6674")
RULE  = colors.HexColor("#d4dae2")
SUNK  = colors.HexColor("#eef1f5")
AMBER = colors.HexColor("#a04d12")

S = getSampleStyleSheet()
title  = ParagraphStyle("t", parent=S["Title"], fontName="Times-Bold",
                        fontSize=27, leading=32, textColor=INK, spaceAfter=8)
sub    = ParagraphStyle("sub", parent=S["Normal"], fontName="Helvetica",
                        fontSize=12.5, leading=18, textColor=MUTED,
                        alignment=TA_CENTER, spaceAfter=6)
h1     = ParagraphStyle("h1", parent=S["Heading1"], fontName="Times-Bold",
                        fontSize=17, leading=21, textColor=INK,
                        spaceBefore=17, spaceAfter=7)
h2     = ParagraphStyle("h2", parent=S["Heading2"], fontName="Helvetica-Bold",
                        fontSize=11.5, leading=15, textColor=AMBER,
                        spaceBefore=12, spaceAfter=4)
body   = ParagraphStyle("b", parent=S["Normal"], fontName="Helvetica",
                        fontSize=9.9, leading=14.6, textColor=BODY,
                        alignment=TA_JUSTIFY, spaceAfter=7)
lead   = ParagraphStyle("lead", parent=body, fontSize=10.6, leading=15.6,
                        textColor=MUTED, spaceAfter=9)
bullet = ParagraphStyle("bl", parent=body, spaceAfter=3, alignment=0)
mono   = ParagraphStyle("m", parent=S["Normal"], fontName="Courier",
                        fontSize=8.4, leading=11.6, textColor=INK,
                        backColor=SUNK, borderPadding=7, spaceBefore=5, spaceAfter=9)
note   = ParagraphStyle("n", parent=body, fontSize=9.3, leading=13.4,
                        textColor=MUTED, leftIndent=10, spaceAfter=8)
cap    = ParagraphStyle("cap", parent=body, fontSize=8.6, leading=12,
                        textColor=MUTED, spaceBefore=2, spaceAfter=11)

story: list = []


def P(text, style=body):
    story.append(Paragraph(text, style))


def H1(text):
    story.append(Paragraph(text, h1))


def H2(text):
    story.append(Paragraph(text, h2))


def code(text):
    story.append(Paragraph(text.replace("\n", "<br/>").replace(" ", "&nbsp;"), mono))


def bullets(items):
    story.append(ListFlowable(
        [ListItem(Paragraph(i, bullet), leftIndent=13, value="circle") for i in items],
        bulletType="bullet", start="circle", leftIndent=13, bulletFontSize=6,
        spaceAfter=8))


def table(rows, widths, align_right=(), header=True, caption=None):
    data = [[Paragraph(f"<b>{c}</b>" if header and r == 0 else str(c),
                       ParagraphStyle("c", parent=body, fontSize=8.8, leading=12,
                                      alignment=2 if (c_i in align_right and r > 0) else 0,
                                      spaceAfter=0))
             for c_i, c in enumerate(row)] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("TOPPADDING", (0, 0), (-1, -1), 5),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
             ("LEFTPADDING", (0, 0), (-1, -1), 7),
             ("RIGHTPADDING", (0, 0), (-1, -1), 7),
             ("LINEBELOW", (0, 0), (-1, -2), 0.4, RULE),
             ("BOX", (0, 0), (-1, -1), 0.6, RULE)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), SUNK),
                  ("LINEBELOW", (0, 0), (-1, 0), 0.8, RULE)]
    t.setStyle(TableStyle(style))
    story.append(t)
    if caption:
        story.append(Paragraph(caption, cap))
    else:
        story.append(Spacer(1, 9))


# ============================== COVER ==============================
AUTHOR = "Sai Hasin Chowdary Gudapati"
ROLL_NO = "24211A6799"

story.append(Spacer(1, 44 * mm))
P("Smart Traffic Prediction and<br/>Route Intelligence for Hyderabad", title)
P("A complete account of what was built, how, and what it showed", sub)
story.append(Spacer(1, 14 * mm))

author_style = ParagraphStyle("auth", parent=S["Normal"], fontName="Helvetica-Bold",
                              fontSize=13, leading=18, textColor=INK,
                              alignment=TA_CENTER, spaceAfter=3)
roll_style = ParagraphStyle("roll", parent=sub, fontName="Courier",
                            fontSize=11, leading=16, spaceAfter=2)
P(AUTHOR, author_style)
P(f"Roll No. {ROLL_NO}", roll_style)
story.append(Spacer(1, 6 * mm))
P("Project report &middot; August &ndash; September 2026", sub)
story.append(Spacer(1, 24 * mm))

table([
    ["Road segments monitored", "16,242"],
    ["Collection polls gathered", "473 over 23 days"],
    ["Forecasting models compared", "11"],
    ["Programme code written", "4,047 lines across 39 modules"],
    ["Live web portal", "Yes, with 15-60 minute forecasts"],
], [95 * mm, 55 * mm], header=False)

story.append(PageBreak())

# ============================== 1 ==============================
H1("1. What this project is")
P("Imagine you want to leave home and reach the other side of Hyderabad. Two questions "
  "matter: how bad is the traffic right now, and how bad will it be by the time you get "
  "there? Most maps answer the first. This project answers both.", lead)

P("The system does four things, and all four run on real, live data:")
bullets([
    "<b>Watches</b> the speed of traffic on 16,242 stretches of road across Hyderabad, "
    "checking again every 15 minutes during busy hours.",
    "<b>Decides what counts as congestion</b> for each road separately. A narrow lane at "
    "25 km/h is perfectly normal; the Outer Ring Road at 25 km/h means something is wrong. "
    "The system compares each road against its own usual speed, not a fixed number.",
    "<b>Predicts</b> what the speed will be 15, 30, 45 and 60 minutes from now, for every "
    "one of those roads.",
    "<b>Plans a route</b> from any address to any other, with turn-by-turn directions, "
    "choosing the path that will be fastest given predicted traffic rather than current "
    "traffic.",
])

H2("Why this is harder than it sounds")
P("A traffic map is easy to imagine and hard to build, for three reasons that shaped every "
  "decision in this project:")
bullets([
    "<b>Traffic data costs money.</b> The service that provides it allows only 2,500 "
    "requests a day on the free plan. Covering a city of 7,200 square kilometres within "
    "that limit required a specific technique described in Section 3.",
    "<b>History cannot be bought.</b> The service reports only what is happening right now. "
    "There is no archive to download. Every hour of history in this project had to be "
    "collected an hour at a time, starting the day the programme first ran.",
    "<b>Roads are connected, and traffic spreads.</b> A jam on one road slows the roads "
    "feeding into it. Capturing that requires treating the city as a network, not as "
    "thousands of independent roads.",
])

# ============================== 2 ==============================
H1("2. The tools used, and what each one is for")
P("Everything below is free and open source apart from the traffic data itself, which uses "
  "a free-tier account.", lead)

H2("Programming language and environment")
table([
    ["Tool", "What it is", "Why it was used here"],
    ["Python 3.12", "A programming language",
     "Nearly all data and machine-learning tools are written for it"],
    ["Virtual environment", "A private, isolated set of installed tools",
     "Keeps this project's tools separate from the rest of the computer"],
], [32 * mm, 52 * mm, 66 * mm])

H2("Getting and handling the data")
table([
    ["Tool", "What it is", "Why it was used here"],
    ["TomTom Traffic API", "A commercial traffic data service",
     "Supplies live speed for every road; the only paid-tier component"],
    ["OpenStreetMap", "A free, public map of the world made by volunteers",
     "Supplies the shape and connections of Hyderabad's roads"],
    ["OSMnx", "A Python tool for downloading maps as networks",
     "Fetches Hyderabad's road network and turns it into a mathematical graph"],
    ["pandas", "A tool for working with tables of data",
     "Holds and processes millions of speed readings"],
    ["GeoPandas / Shapely", "Tools for working with shapes and coordinates",
     "Handles road geometry: lengths, directions, distances, overlaps"],
    ["Parquet", "A compressed file format for tables",
     "Stores 275 MB of readings that would be several gigabytes as plain text"],
    ["httpx", "A tool for making internet requests",
     "Fetches traffic data from TomTom, many tiles at once"],
], [32 * mm, 52 * mm, 66 * mm])

H2("Machine learning")
table([
    ["Tool", "What it is", "Why it was used here"],
    ["PyTorch", "A machine-learning library",
     "Builds and trains the neural networks (LSTM, GRU, STGCN, GCN, GAT)"],
    ["scikit-learn", "A classical machine-learning library",
     "Provides linear regression and random forest"],
    ["XGBoost", "A gradient-boosting library",
     "A strong, very fast classical model, used as a serious competitor"],
    ["NetworkX", "A library for working with networks and graphs",
     "Builds the road graph and finds shortest paths for routing"],
], [32 * mm, 52 * mm, 66 * mm])

H2("The website")
table([
    ["Tool", "What it is", "Why it was used here"],
    ["FastAPI", "A tool for building web services in Python",
     "Serves the traffic data and routes to the browser"],
    ["Uvicorn", "A web server",
     "Runs the FastAPI service so a browser can reach it"],
    ["Leaflet", "A JavaScript map library",
     "Draws the interactive map of Hyderabad in the browser"],
    ["Cloudflare Tunnel", "A tool that gives a private computer a public web address",
     "Makes the portal reachable from any device, free of charge"],
], [32 * mm, 52 * mm, 66 * mm])

story.append(PageBreak())

# ============================== 3 ==============================
H1("3. Step one: collecting live traffic")
P("This was the first thing built and the hardest to get right, because of the 2,500 "
  "requests per day limit.", lead)

H2("The decision that made the project affordable")
P("TomTom offers traffic data in two different shapes, and choosing correctly here was "
  "worth more than any other single decision in the project.")
table([
    ["Method", "What one request returns", "Cost to cover Hyderabad"],
    ["Flow Segment Data", "The speed at one single point on one road",
     "Millions of requests per day &mdash; impossible"],
    ["Vector Flow Tiles", "Every road inside one square tile of the map",
     "91 requests per round &mdash; affordable"],
], [34 * mm, 56 * mm, 60 * mm],
    caption="A map tile is a square piece of the map, like one tile of a bathroom floor. "
            "Asking for a tile returns every road inside it at once.")

H2("Spending the budget where traffic actually changes")
P("Even with tiles, checking all of Hyderabad every 15 minutes does not fit in the budget. "
  "But traffic on a rural highway at 3 a.m. barely changes, while traffic in the city "
  "centre at 6 p.m. changes minute by minute. So the city was split into two zones checked "
  "at different rates:")
table([
    ["Zone", "Area covered", "Detail", "Busy hours", "Quiet hours", "Requests/day"],
    ["core", "City, ~650 km&sup2;", "Fine", "every 15 min", "every 2 h", "2,107"],
    ["region", "Metro, ~7,200 km&sup2;", "Coarse", "every 3 h", "every 3 h", "336"],
    ["", "", "", "", "<b>Total</b>", "<b>2,443</b>"],
], [20 * mm, 38 * mm, 18 * mm, 26 * mm, 26 * mm, 22 * mm],
    align_right=(5,))

P("Busy hours are 07:00&ndash;11:00 and 16:00&ndash;21:00. The total of 2,443 fits inside "
  "the 2,500 limit with a small margin for retries. The programme refuses to start if the "
  "settings would exceed the budget, so the quota cannot be overspent by accident.")

H2("What one collection round produces")
code("[2026-09-06 21:18] core    29,196 roads,  149 new shapes, 1,016 congested,  4s\n"
     "[2026-09-06 21:18] region  18,182 roads,  317 new shapes, 1,070 congested,  2s")
P("Each round takes about three seconds and writes one file. Files are never appended to, "
  "so a crash or a power cut can never damage data already collected.")

story.append(PageBreak())

# ============================== 4 ==============================
H1("4. Step two: the road network")
P("Traffic readings are useless without knowing which road they belong to and which roads "
  "connect to which.", lead)

P("Hyderabad's road network was downloaded from OpenStreetMap and processed:")
table([
    ["Stage", "Result"],
    ["Roads downloaded (motorway down to tertiary)", "20,266"],
    ["After cutting long roads into pieces of at most 800 m", "21,744 segments"],
    ["Connections between segments", "45,883"],
    ["Segments that live traffic data actually reaches", "16,242 (75%)"],
], [110 * mm, 40 * mm], align_right=(1,))

H2("Why roads are cut into pieces")
P("A single road in the map data might run for 5 kilometres. Traffic on the first kilometre "
  "can be completely different from the last. Cutting roads into segments of at most 800 "
  "metres means each piece describes one consistent stretch of traffic.")

H2("Turning the map into a graph")
P("A <b>graph</b>, in mathematics, is simply a set of things and the connections between "
  "them &mdash; like stations and railway lines. This project uses two different graphs, "
  "and confusing them would break everything:")
table([
    ["Graph", "The things", "The connections", "Used for"],
    ["Line graph", "Road segments", "Traffic can flow from one into the next",
     "Prediction models"],
    ["Road graph", "Junctions", "The road between two junctions",
     "Route finding"],
], [26 * mm, 30 * mm, 52 * mm, 42 * mm])

P("The prediction models need the first, because they answer \"if this road slows down, "
  "what happens to the roads it feeds?\" The route finder needs the second, because a "
  "journey is a sequence of junctions.")

# ============================== 5 ==============================
H1("5. Step three: joining the two data sources")
P("This step was not in the original plan and turned out to be essential.", lead)

P("The traffic service returns road shapes, but with no names or identity numbers. The map "
  "has named, identified roads. Nothing links the two. Every reading therefore has to be "
  "matched to a map road purely by <i>where it is</i>. This is called <b>map matching</b> "
  "or <b>conflation</b>.")

H2("How the matching works")
bullets([
    "Walk along each traffic shape, dropping a point every 50 metres.",
    "For each point, find the nearest map road within 25 metres.",
    "Check that the two run in roughly the same direction, within 30 degrees.",
    "A traffic shape belongs to whichever road most of its points landed on.",
])
P("The direction check matters more than it appears. A divided highway has two carriageways "
  "about 20 metres apart running in opposite directions. Without checking direction, "
  "eastbound traffic would regularly be recorded on the westbound road.")
P("<b>Result:</b> 75% of map segments matched, with an average error of 3.0 metres "
  "&mdash; roughly the width of one traffic lane.")

story.append(PageBreak())

# ============================== 6 ==============================
H1("6. Step four: preparing the data for learning")

H2("Building a table of speeds over time")
P("All readings are combined into one large table: one row per 15-minute period, one "
  "column per road segment, each cell holding a speed. This is the shape every forecasting "
  "model expects. The current table holds 463 time periods across 7,163 road segments.")

H2("Working out each road's normal speed")
P("To say a road is congested you must know what it looks like when it is not. This is "
  "called the <b>free-flow speed</b>.")
P("The first approach asked TomTom for it directly. That turned out to be wrong twice over: "
  "the service omits roads it has nothing to draw (38% of the network missing), and it cost "
  "an extra 91 requests a day. The final approach takes each road's own 95th-percentile "
  "observed speed &mdash; near its fastest, ignoring rare outliers. That is what free-flow "
  "speed means anyway.")
table([
    ["", "From the service", "From collected history"],
    ["Roads with a baseline", "62%", "97%"],
    ["Extra requests per day", "91", "0"],
    ["Improves over time", "No", "Yes"],
], [46 * mm, 42 * mm, 42 * mm], align_right=(1, 2))

H2("Features: what the model is allowed to see")
P("A model cannot read a clock. Time has to be handed to it as numbers, and naively using "
  "\"hour = 0 to 23\" tells the model that 23:00 and 00:00 are as far apart as possible, "
  "when in fact they are adjacent. So time is converted into a pair of wave values (sine "
  "and cosine) that wrap around correctly. The same is done for day of the week.")
P("For each prediction the model sees: the last 8 speed readings for that road (two hours "
  "of history), the time of day, the day of week, and whether it is a weekend.")

H2("Scaling")
P("Each road is measured against its own average rather than a city-wide one. Without this, "
  "a 90 km/h ring road would dominate the learning and a 25 km/h lane would be treated as "
  "noise.")

story.append(PageBreak())

# ============================== 7 ==============================
H1("7. Step five: the forecasting models")
P("Eleven methods were built and compared on identical data. They fall into five families.",
  lead)

table([
    ["Family", "Models", "What it assumes"],
    ["Trivial baselines", "Persistence, historical average",
     "Nothing will change; or things are always average"],
    ["Classical statistics", "Linear regression",
     "Speed is a straight-line combination of past speeds"],
    ["Tree ensembles", "Random forest, XGBoost",
     "Many simple yes/no rules, combined"],
    ["Sequence models", "LSTM, GRU",
     "Recent history has a pattern worth remembering"],
    ["Graph models", "GCN, GAT, STGCN, DCRNN-lite",
     "Neighbouring roads affect each other"],
], [30 * mm, 44 * mm, 76 * mm])

H2("What each one actually does")
bullets([
    "<b>Persistence</b> predicts that the speed in an hour equals the speed now. Simple, "
    "and surprisingly hard to beat.",
    "<b>Historical average</b> predicts each road's usual speed, ignoring current conditions.",
    "<b>Linear regression</b> fits one straight-line formula to the inputs.",
    "<b>Random forest</b> builds hundreds of decision trees and averages them.",
    "<b>XGBoost</b> builds trees one after another, each correcting the last one's mistakes.",
    "<b>LSTM and GRU</b> are neural networks designed for sequences. They carry a memory of "
    "what happened earlier in the input and decide what to keep or forget.",
    "<b>GCN and GAT</b> are graph networks. They mix each road's information with its "
    "neighbours'. Used alone here as a deliberate test, with no history at all.",
    "<b>STGCN and DCRNN-lite</b> combine both ideas: history over time and influence between "
    "connected roads. These are the models the project's title is really about.",
])

H2("How they were judged fairly")
bullets([
    "All eleven trained on the same data and were scored on the same held-out days.",
    "<b>Whole days</b> were held back for testing, never a percentage slice. Section 9 "
    "explains why this matters enormously.",
    "Only genuinely observed readings were scored. Filled-in gaps were allowed as input but "
    "never used as an answer.",
    "Results are reported on the roads whose speed <i>actually changed</i>, not on all roads.",
])

H2("Why that last point decides everything")
P("Most roads at most times are not changing. The median speed change across an hour is "
  "0.00 km/h. If you score a model across all roads, you mostly measure how well it "
  "reproduces \"nothing happened\".")
table([
    ["Model", "Error over all roads", "Error on roads that changed"],
    ["Persistence", "2.39 km/h &mdash; 4th best", "6.79 km/h &mdash; worst of eleven"],
], [40 * mm, 45 * mm, 55 * mm])
P("Judging on the left-hand column would have selected a model that is useless at exactly "
  "the moments the system exists for.")

story.append(PageBreak())

# ============================== 8 ==============================
H1("8. Results")
P("Ranked by error on the 34% of predictions where speed genuinely changed. Lower is "
  "better. Measured in kilometres per hour.", lead)

table([
    ["#", "Model", "Error (km/h)", "Training time"],
    ["1", "LSTM", "4.16", "1,333 s"],
    ["2", "GRU", "4.18", "1,990 s"],
    ["3", "STGCN", "4.20", "4,283 s"],
    ["4", "XGBoost", "4.21", "<b>9 s</b>"],
    ["5", "Random forest", "4.24", "23 s"],
    ["6", "DCRNN-lite", "4.39", "2,335 s"],
    ["7", "GCN", "4.47", "866 s"],
    ["8", "GAT", "4.52", "1,382 s"],
    ["9", "Linear regression", "4.61", "12 s"],
    ["10", "Historical average", "4.80", "0 s"],
    ["11", "Persistence", "6.79", "0 s"],
], [10 * mm, 60 * mm, 38 * mm, 42 * mm], align_right=(2, 3))

H2("Reading the table honestly")
bullets([
    "<b>The top five are within 0.08 km/h of each other.</b> On this amount of test data "
    "that difference is noise. Saying \"the LSTM wins\" claims more than the evidence "
    "supports; the correct statement is that five methods are indistinguishable.",
    "<b>XGBoost is remarkable value.</b> It comes within 1.2% of the best while training in "
    "9 seconds against the LSTM's 1,333 and STGCN's 4,283 &mdash; roughly 150 and 475 times "
    "faster.",
    "<b>The graph does not yet earn its place.</b> STGCN matches the LSTM at three times the "
    "cost. GCN and GAT, which use the road network but no history, land at or below the "
    "\"always predict average\" baseline. That tells us precisely where the signal is: "
    "almost all of it is in the road's own recent history, not in its neighbours.",
])

H2("What the data itself shows")
P("Beyond the models, the collected data reproduces Hyderabad's daily rhythm clearly:")
code("02:00   30.0 km/h   free flowing overnight\n"
     "09:00   25.0 km/h   morning peak\n"
     "18:00   20.0 km/h   evening peak, the slowest hour\n"
     "23:00   27.6 km/h   recovering")
P("The evening peak is consistently worse than the morning one, and congested-road counts "
  "rise from roughly 400 at night to over 2,400 at 19:00.")

story.append(PageBreak())

# ============================== 9 ==============================
H1("9. Problems found and corrected")
P("Four faults were found during development. Each would have produced a system that "
  "appeared to work, reported believable numbers, and was quietly worthless. They are "
  "recorded here because finding them is a genuine part of the work.", lead)

H2("Fault 1: every road was mirrored inside its own map tile")
P("The tile format stores vertical position measured from the bottom; map tiles measure "
  "from the top. Nothing errors &mdash; roads simply appear flipped within their tile. "
  "The first matching run linked only 12% of roads, which looked like a settings problem.")
code("before  average distance to nearest real road   2,887 m\n"
     "after   average distance to nearest real road      10.4 m")
P("<b>Effect of the fix:</b> coverage rose from 12% to 75%, and average error fell from "
  "11.6 m to 3.0 m.")

H2("Fault 2: no training example was continuous in time")
P("Periods with no readings are removed before building training examples. That means two "
  "neighbouring rows in the table are not necessarily neighbouring in time. Sliding a "
  "two-hour window across rows was therefore joining last night to this morning and "
  "presenting it to the model as consecutive 15-minute steps.")
code("training set   338 examples   0 continuous   worst jump   34 hours\n"
     "validation      50 examples   0 continuous   worst jump  141 hours\n"
     "test            26 examples   0 continuous   worst jump   12 hours")
P("Not one example out of 414 was actually continuous. The sequence models were being asked "
  "to learn time patterns from sequences that contained none. Examples spanning a gap are "
  "now rejected; the worst remaining jump is 60 minutes, which is within the range the "
  "gap-filler legitimately covers.")

H2("Fault 3: the test data covered a single time of day")
P("Holding back the last 15% of the data sounds reasonable, and on a short recording it is "
  "wrong: those readings are consecutive, so they all come from roughly the same time of "
  "day, with no weekend at all. Time-of-day inputs then became guesswork, and linear "
  "regression scored worse than predicting the average.")
code("training data   time-of-day range   full 24-hour cycle\n"
     "test data       time-of-day range   one narrow band")
P("Testing now holds back <b>whole days</b>. Linear regression's error fell from 7.81 to "
  "2.50 km/h &mdash; the model had been fine all along; the examination was not.")

H2("Fault 4: road shapes change as traffic changes")
P("The traffic service splits roads wherever the speed changes, so the shapes themselves "
  "move about as traffic moves &mdash; measured at 14% changing between one round and the "
  "next. Anything identified by shape therefore accumulates no history. The map's own road "
  "identity had to become the permanent key, with shapes matched onto it each round.")

story.append(PageBreak())

# ============================== 10 ==============================
H1("10. The live portal")
P("A web page, reachable from any device, showing everything the system knows.", lead)
bullets([
    "A map of Hyderabad with every monitored road coloured by how congested it is, "
    "switchable between live conditions and forecasts 15, 30, 45 or 60 minutes ahead.",
    "A route planner accepting place names or building names &mdash; including Hyderabad "
    "apartment complexes that public map data does not contain &mdash; with turn-by-turn "
    "directions. Tapping an instruction moves the map to that turning.",
    "Separate travel-time profiles for car, motorcycle and bicycle. Bicycles avoid "
    "motorways, so they are often routed a longer way round.",
    "A live list of the worst-affected roads, updating every minute.",
    "Every time shown in Indian Standard Time, with the age of the data displayed beside "
    "it, turning amber when it becomes old.",
])

H2("How it runs")
table([
    ["Process", "What it does", "Needed for"],
    ["collector", "Fetches traffic every 15 minutes", "Data staying current"],
    ["refresh", "Recomputes forecasts every 20 minutes", "Predictions staying current"],
    ["portal", "Serves the web page", "The site working at all"],
], [26 * mm, 62 * mm, 62 * mm])

P("A single command starts all three. A second command publishes a public web address "
  "through Cloudflare, so the portal can be opened from a phone anywhere, at no cost.")

# ============================== 11 ==============================
H1("11. Limitations, stated plainly")
bullets([
    "<b>Collection ran at 47% of schedule.</b> 463 time periods over 23 days, covering all "
    "seven weekdays and 166 of 168 weekday-hour combinations &mdash; but most of those "
    "combinations were seen once or twice, not four times. Weekly patterns are observed, "
    "not confirmed.",
    "<b>Forecasts need two hours of uninterrupted collection</b> before they can be produced "
    "at all, because eight consecutive readings are required. Stop-start collection produces "
    "a permanently out-of-date forecast &mdash; correctly reported as such rather than "
    "hidden.",
    "<b>The motorcycle travel times rest on an assumption.</b> The data describes general "
    "traffic; motorcycles are modelled as recovering half the speed lost to congestion. "
    "Nothing collected confirms that figure.",
    "<b>History cannot be recovered.</b> The data begins the day collection began.",
    "<b>The models' training examples are not independent.</b> What looks like 345,058 "
    "examples is really 79 moments in time multiplied by 7,152 roads. More roads does not "
    "mean more evidence about time; only more days does.",
])

H1("12. Conclusion")
P("The result this project's title invites &mdash; that a graph neural network beats "
  "traditional methods &mdash; is not what three weeks of data supports. The road network "
  "added nothing measurable; a nine-second gradient-boosted model matched a seventy-one-"
  "minute graph network; and the graph-only tests show why, by performing no better than "
  "predicting each road's average.")
P("That is a more interesting finding than the expected one, and it is defensible because "
  "the graph-only tests establish it rather than merely asserting it. The graph model is "
  "also the only one whose training data still grows with time: it consumes all 7,163 roads "
  "in a single example, so it has 291 examples where the LSTM has 345,058. Repeating the "
  "comparison at four weeks is the natural next step.")
P("What exists today is a complete, working system: live city-wide monitoring, congestion "
  "detection against per-road baselines, forecasting at four horizons, address-level route "
  "planning with turn-by-turn directions, and a public web portal &mdash; all running "
  "against real Hyderabad traffic.")


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.6)
    canvas.setFillColor(MUTED)
    if doc.page > 1:
        canvas.drawString(20 * mm, 12 * mm,
                          "Smart Traffic Prediction and Route Intelligence for Hyderabad")
        canvas.drawCentredString(105 * mm, 12 * mm, f"{AUTHOR}  &middot;  {ROLL_NO}"
                                 .replace("&middot;", "·"))
        canvas.drawRightString(190 * mm, 12 * mm, str(doc.page))
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.4)
        canvas.line(20 * mm, 15 * mm, 190 * mm, 15 * mm)
    canvas.restoreState()


doc = BaseDocTemplate(str(OUT), pagesize=A4,
                      leftMargin=20 * mm, rightMargin=20 * mm,
                      topMargin=18 * mm, bottomMargin=20 * mm,
                      title="Smart Traffic Prediction and Route Intelligence for Hyderabad",
                      author=f"{AUTHOR} ({ROLL_NO})",
                      subject="Project report, August-September 2026")
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
doc.addPageTemplates([PageTemplate(id="all", frames=[frame], onPage=footer)])
doc.build(story)
print(f"wrote {OUT}  ({OUT.stat().st_size/1024:.0f} KB)")
