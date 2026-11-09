# Smart Traffic Prediction and Route Intelligence for Hyderabad

Real-time traffic monitoring, congestion forecasting and route recommendation
for Hyderabad, built on TomTom live traffic + an OpenStreetMap road graph +
spatio-temporal graph neural networks.

## Architecture

Two TomTom endpoints exist and the choice between them decides whether
city-wide coverage is affordable:

| | Flow Segment Data | **Vector Flow Tiles** |
|---|---|---|
| Cost | 1 request per road segment | 1 request per *tile* |
| City-wide GHMC | millions/day | **49/poll at zoom 13** |
| Returns | speeds for one point | every road in the tile |
| Used here for | spot-validation | **the main collector** |

City-wide Hyderabad is only viable on tiles. That has one consequence worth
understanding up front: tile road geometry carries **no stable identifier**, so
flow readings have to be matched onto the OSM graph geometrically. That
conflation step (`conflate.py`) is the price of city-wide coverage.

```
OSM (osmnx)                    TomTom Vector Flow Tiles
     |                                  |
     v                                  v
road_network.py                  tile_collector.py     (every N min, forever)
     | segments + topology              | road geoms + speeds (geom_key)
     +--------------> conflate.py <-----+
                          | geom_key -> seg_id
                          v
                    aggregate.py  ->  speed_matrix.parquet  (time x seg_id)
                          |
                    freeflow.py   ->  per-segment baselines
                          v
                    build_graph.py  ->  edge_index.npy
                          v
                 features -> LSTM/GRU + ST-GNN
                          v
                congestion map + route engine
```

### Why `seg_id` is the identity, not the tile geometry

TomTom splits flow features wherever speed changes, so feature boundaries move
with traffic — measured at **~14% of geometries changing between consecutive
polls**. A geometry hash therefore accumulates no history and cannot key a time
series. Every poll is projected onto stable OSM segment ids by `conflate.py`,
and `aggregate.py` builds the actual training matrix from that.

Segments are the graph **nodes**; they are connected when traffic can flow from
one into the next through a shared intersection (the line graph of the road
network). That is the input format DCRNN / STGCN / Graph WaveNet expect.

## The quota is the binding constraint

Target coverage is the **full HMDA region (~7,200 km²)** on the **free tier
(2,500 requests/day)**. A flat interval cannot do that — the cheapest uniform
option that fits is zoom 11 hourly, i.e. motorways only, which is too coarse a
graph to learn congestion propagation on.

The fix is to stop polling uniformly. Traffic varies enormously inside the
core and barely at all on rural HMDA highways, so resolution follows the
variance:

| Tier | Area | Zoom | Peak | Off-peak | Tiles | Req/day |
|---|---|---|---|---|---|---|
| `core` | GHMC (~650 km²) | 13 | 20 min | 60 min | 49 | 2,107 |
| `region` | HMDA (~7,200 km²) | 11 | 180 min | 180 min | 42 | 378 |
| | | | | | | **2,485 / 2,500** |

Peak = 07:00–11:00 and 16:00–21:00 IST. That buys 20-minute resolution on the
arterials during the hours that matter, while still covering the whole region.
Run `python -m src.data.budget --grid` to see the full cost surface, and
`--quota N` to re-plan against a bigger key. The collector refuses to start if
the configured tiers exceed the budget.

Two further facts that shape the schedule:

1. **You cannot backfill.** The API returns *now* only. The training set starts
   accumulating the day the collector starts — budget 3-4 weeks before weekly
   seasonality is learnable. Start collecting early, even on a provisional config.
2. **Free-flow speed is static.** It is recovered once as
   `absolute / relative` and cached, not re-fetched every poll — hence the
   `+ n_tiles` daily refresh term in the budget maths.

## Quickstart

```bash
python -m venv .venv && .venv\Scripts\activate
```

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and paste your TomTom key, then:

Check how much usable data you have and how much is still needed:

```bash
python -m src.data.status
```

Check the request plan fits your quota:

```bash
python -m src.data.budget
```

Build the road graph (once — HMDA-wide, takes a few minutes):

```bash
python -m src.data.road_network
```

```bash
python -m src.graph.build_graph
```

Start collecting. Do this early: history cannot be backfilled.

```bash
python -m src.data.tile_collector --once
```

```bash
python -m src.data.tile_collector
```

Once a poll has landed, map the tile roads onto the OSM graph:

```bash
python -m src.data.conflate
```

## Configuration

Everything tunable lives in [config/config.yaml](config/config.yaml): coverage
area (`ghmc` / `orr` / `hmda`), tile zoom, poll interval, OSM road classes,
segment length bounds and conflation tolerances.

## Layout

| Path | Purpose |
|---|---|
| [src/config.py](src/config.py) | paths, YAML config, API key |
| [src/data/tiles.py](src/data/tiles.py) | slippy-map tile arithmetic |
| [src/data/tomtom_tiles.py](src/data/tomtom_tiles.py) | vector flow tile client + pbf decode |
| [src/data/budget.py](src/data/budget.py) | quota calculator |
| [src/data/status.py](src/data/status.py) | collection progress: uptime, weekly coverage, days remaining |
| [src/refresh.py](src/refresh.py) | keeps forecasts current; `--loop` to run continuously |
| [src/data/schedule.py](src/data/schedule.py) | tiered peak-aware polling schedule |
| [src/data/tile_collector.py](src/data/tile_collector.py) | **the main collector** |
| [src/data/conflate.py](src/data/conflate.py) | map-match tile roads onto OSM segments |
| [src/features/dataset.py](src/features/dataset.py) | supervised sequences for the LSTM |
| [src/features/graph_dataset.py](src/features/graph_dataset.py) | (T, N) tensors + subgraph for the ST-GNN |
| [src/models/lstm.py](src/models/lstm.py) | LSTM/GRU baseline |
| [src/models/stgnn.py](src/models/stgnn.py) | bidirectional diffusion convolution |
| [src/models/train.py](src/models/train.py) | LSTM training + baseline comparison |
| [src/models/train_stgnn.py](src/models/train_stgnn.py) | ST-GNN training, same metrics |
| [src/models/classical.py](src/models/classical.py) | ridge / random forest / XGBoost |
| [src/models/graph_models.py](src/models/graph_models.py) | GCN, GAT, STGCN behind one interface |
| [src/models/benchmark.py](src/models/benchmark.py) | **runs the whole ladder on one eval set** |
| [src/api/main.py](src/api/main.py) | dashboard API |
| [src/api/static/index.html](src/api/static/index.html) | dashboard UI |
| [src/viz/congestion_map.py](src/viz/congestion_map.py) | standalone Folium map |
| [src/routing/router.py](src/routing/router.py) | travel-time routing |
| [src/routing/places.py](src/routing/places.py) | Hyderabad landmark gazetteer |
| [src/data/current.py](src/data/current.py) | current state per segment |
| [src/data/aggregate.py](src/data/aggregate.py) | per-segment speed matrix on a regular time grid |
| [src/data/freeflow.py](src/data/freeflow.py) | free-flow baselines from history |
| [src/data/road_network.py](src/data/road_network.py) | OSM download + segmentation |
| [src/data/tomtom_client.py](src/data/tomtom_client.py) | point Flow API client (validation) |
| [src/data/collector.py](src/data/collector.py) | point-query collector |
| [src/graph/build_graph.py](src/graph/build_graph.py) | line-graph `edge_index` for PyG |

## Current graph

Built from the full HMDA bbox at motorway..tertiary:

```
OSM edges            20,266
segments (nodes)     21,744
directed edges       45,883
mean out-degree        2.11     (each segment feeds ~2 others: correct for a road line graph)
isolated nodes             32
```

The `region` tier polls zoom 11, which returns highways only — so most of
these 21,744 segments will never receive live data. After the first poll and
`conflate.py`, rebuild with `--covered-only` to prune the graph to segments
that actually carry a signal.

## Modelling

```bash
python -m src.data.aggregate --tier core
```

```bash
python -m src.features.dataset --tier core
```

```bash
python -m src.models.train
```

The LSTM shares weights across all segments and sees only one road's recent
speed plus cyclical time-of-day / day-of-week features. It has no idea the
roads are connected — deliberately. **This is the number the ST-GNN has to beat
to justify the graph at all.**

### Always read the second table

Most segment-hours barely move: median speed change over 60 minutes is
**0.00 km/h**, and 76% of pairs change by less than 1 km/h. An average over all
samples therefore mostly measures how well a model reproduces "nothing
happened", which is why `train.py` also scores the subset where traffic
actually changed:

First **held-out** results (79 bins, 5 days, all 24 hours covered):

| model | MAE all | MAE moving >2 km/h |
|---|---|---|
| persistence | 3.03 | 7.10 |
| historical avg | 3.32 | 5.38 |
| ST-GNN | 3.02 | 4.68 |
| **LSTM** | **2.93** | **4.58** |

Persistence looks respectable overall and collapses on the 42% that matter.
Judge every future model on the right-hand column.

Note the movers share rose from 14% to 42% once evening-peak hours were
collected — early runs were scored almost entirely on roads that were not
moving, which flattered every model.

### ST-GNN

```bash
python -m src.features.graph_dataset --tier core
```

```bash
python -m src.models.train_stgnn
```

Diffusion convolution implemented directly on a sparse adjacency (no
torch-geometric dependency), running **both ways** along the graph — congestion
propagates backwards from a jam more strongly than forwards, so a
forward-only operator misses the dominant effect.

**One sample is one snapshot of the whole city.** The LSTM gets ~127,000
training samples from 36 time bins because every segment counts separately; the
ST-GNN gets 18. Same data, three orders of magnitude fewer examples. ST-GNN
samples scale with *time*, never with segment count — this is the single most
important consequence of the collection schedule.

Held-out movers MAE: **ST-GNN 4.68 vs LSTM 4.58** — within 2% of each other,
while the ST-GNN trained on **49 samples against the LSTM's 345,058**. The
architecture is working; it is simply starved. Expect it to pass the LSTM as
bins accumulate, since its sample count is the one still growing fastest.

### The model ladder

```bash
python -m src.models.benchmark
```

Eleven models, one identical evaluation set, built from a single source so the
comparison isolates the model rather than the data prep.

| tier | models | role |
|---|---|---|
| trivial | persistence, historical average | the bar everything must clear |
| classical | ridge, random forest, XGBoost | flattened window → 36 features |
| temporal | LSTM, GRU | sequence, no graph |
| spatial | GCN, GAT | **ablations** — one snapshot, no history |
| spatio-temporal | STGCN, DCRNN-lite | the real contenders |

GCN and GAT are ablations, not competitors. They see a single snapshot with no
history, which answers "what is the graph worth on its own?" — and the answer
so far is *roughly nothing*: both land at or below the historical-average
baseline. Reporting them as peers of the LSTM would be misleading.

**Rank on the movers column, never on overall MAE.** Persistence scores 2.39
overall — fourth best of eleven — and 6.79 on segments that are actually
changing, dead last. Ranking on overall MAE picks a model that is useless at
exactly the moments the system exists for.

### Results at 422 bins (~1 week equivalent)

Held out on whole days, ranked by MAE on the 34% of targets moving >2 km/h:

| # | model | MAE move | MAE all | train |
|---|---|---|---|---|
| 1 | LSTM | 4.16 | 2.05 | 1,333s |
| 2 | GRU | 4.18 | 2.05 | 1,990s |
| 3 | STGCN | 4.20 | 2.24 | 4,283s |
| 4 | XGBoost | 4.21 | 2.08 | **9s** |
| 5 | Random Forest | 4.24 | 2.06 | 23s |
| 6 | DCRNN-lite | 4.39 | 2.32 | 2,335s |
| 7 | GCN | 4.47 | 2.21 | 866s |
| 8 | GAT | 4.52 | 2.29 | 1,382s |
| 9 | linear | 4.61 | 2.50 | 12s |
| 10 | historical avg | 4.80 | 3.23 | 0s |
| 11 | persistence | 6.79 | 2.39 | 0s |

Three things this says, none of them flattering to the deep models:

1. **The top five span 0.08 km/h.** On 31 test windows that is noise. They are
   not distinguishable, and claiming the LSTM "wins" overstates the evidence.
2. **XGBoost reaches within 1.2% of the best in 9 seconds** against the LSTM's
   1,333 and STGCN's 4,283. If retraining cost matters at all, it is the
   rational choice.
3. **The graph does not yet pay for itself.** STGCN ties the LSTM at 3x the
   cost; DCRNN-lite is worse. The spatial-only ablations (GCN, GAT) sit near
   the historical-average baseline, which locates the signal: temporal history
   is doing nearly all the work. Graph sample count is the only one still
   scaling with collection, so this may change — but it is not true at 422 bins.

### Windows must be contiguous in time

Bins with no observations anywhere are dropped before windowing, so **adjacent
rows of the matrix are not necessarily adjacent in time**. Sliding a window
over row indices therefore stitches unrelated moments together and hands them
to the model as consecutive steps.

Measured on this dataset before the check existed:

```
train:  338 windows,  0 contiguous,  worst gap  2,040 min (34 h)
val  :   50 windows,  0 contiguous,  worst gap  8,475 min (141 h)
test :   26 windows,  0 contiguous,  worst gap    720 min (12 h)
```

Every training window spanned a gap. The sequence models were learning
temporal structure from sequences that had none, and the live forecast was
being built from last night's peak spliced onto this morning.

Both `dataset.py` and `graph_dataset.py` now reject any window whose bins are
further apart than the gap-filler would bridge — `(max_gap_bins + 1) *
resample_min`, currently 60 minutes. `predict.py` walks backwards to the most
recent genuinely contiguous run rather than blindly taking the last rows.
Worst gap after the fix: 60 minutes.

### The evaluation split holds out whole days

A trailing-percentage split looks reasonable and is badly wrong on a short
series. With 79 bins, a 15% test slice is a handful of *consecutive* windows,
so the test set lands inside one narrow band of the day. Measured on this data:

```
train tod_sin range [-1.00, 1.00]   (a full daily cycle)
test  tod_sin range [ 0.38, 0.54]   (one time of day)
test  is_weekend    [0.0]           (no weekend at all)
```

Every model was being scored on a single moment, and time-of-day features
became pure extrapolation — which showed up as ridge regression scoring
**worse than predicting the mean** (MAE 2.22 scaled, against 0.73 using speed
history alone). The models were fine; the split was not.

`graph_dataset.py --split-by day` (the default) holds out entire local days
instead, so the test set spans a full daily cycle. Validation is carved from
the tail of train rather than taking a whole day, because collection is uneven
— recent days hold far more bins than early ones, and spending one on
validation starves training.

### How far to trust these numbers

- **Held out, but over a short span.** 79 bins across 5 days. The test split is
  a different few hours from the train split, so a regime shift shows up as
  error the model had no way to anticipate.
- **The 345,058 LSTM samples are not independent.** They are 79 timestamps ×
  7,152 segments. Effective *temporal* sample size is 79, which is why
  validation loss stopped improving after epoch 1 and early stopping fired at
  epoch 6. More segments will not fix this; more days will.
- **All 24 hours are now covered**, and the daily curve is clean: 30 km/h at
  night, 25 km/h midday, 20 km/h through the 17:00–19:00 peak.

## Running the portal live

Three processes, and the portal stays current with no manual steps:

```bash
python -m src.data.tile_collector
```

```bash
python -m src.refresh --loop
```

```bash
.venv/Scripts/python -m uvicorn src.api.main:app --port 8000
```

**Opening the portal itself requires nothing** — the map, routing, directions,
hotspots and address search all read files that already exist. What each extra
process buys:

| To be current | Needs |
|---|---|
| Map, routing, hotspots, search | nothing |
| Live congestion colours | the collector |
| 15/30/45/60-min forecasts | collector + `src.refresh` |

The collector alone keeps the *map* live: the API rebuilds its cache whenever a
new poll lands. Forecasts run through conflation, aggregation and the model, so
they only move when `refresh` runs — about 17 s, since conflation is
incremental and free-flow is skipped unless stale.

A freshly started collector will report the forecast as STALE until roughly two
hours of uninterrupted polling exist: window continuity needs 8 consecutive
15-minute bins, and one poll after a gap cannot provide them.

## Web dashboard

```bash
.venv/Scripts/python -m uvicorn src.api.main:app --reload --port 8000
```

Then open http://localhost:8000. Live congestion map, network stat tiles, a
median-speed sparkline over recent polls, and a route planner that accepts
place names ("gachibowli") or `lat,lon`.

| endpoint | returns |
|---|---|
| `/api/status` | live segment counts, congested/severe, median speed, poll count |
| `/api/congestion?area=ghmc` | GeoJSON, colour-coded, geometry simplified to ~5 m |
| `/api/route?from=…&dest=…&vehicle=…` | path coords, turn-by-turn steps, time now vs free flow, reroute saving |
| `/api/history` | median speed per poll |
| `/api/places` | gazetteer names for autocomplete |
| `/api/vehicles` | available vehicle profiles |

### Vehicles

`car`, `bike` (motorcycle) and `cycle` (bicycle). Bicycles avoid
motorways/trunk roads, which is why they often route *further* — 32 km vs 27 km
on Bachupally → Charminar.

**The motorcycle model is an assumption, not a measurement.** TomTom reports
flow for general traffic, dominated by cars. `jam_relief: 0.5` in
[router.py](src/routing/router.py) means a bike recovers half the gap between
jammed and free-flow speed by filtering through traffic. Nothing in the
collected data validates that number — it is the first thing to revisit if bike
ETAs look wrong.

### Place names

Two layers: a built-in table of ~80 Hyderabad localities (instant, offline),
then an OpenStreetMap geocoding fallback cached to `data/cache/geocode.json`
so any name is fetched at most once. **This is a lookup table and has nothing
to do with the models** — a missing place means it was never typed into the
dict, not that anything needs training.

All derived state is cached against the newest poll file's mtime — the routing
graphs are rebuilt only when a poll actually lands, not per request.

**One trap worth recording:** `/api/history` reads the *conflated per-segment*
series, not the raw tile rows. Raw rows include local streets that appear
nowhere else in the UI, and their median sits ~20 km/h below the arterial
median — which put two numbers labelled "median speed" on one screen
disagreeing by 2x (15 vs 35). Any new panel must draw from the same population
as the stat tiles.

## Forecasting in production

```bash
python -m src.models.production --model lstm
```

```bash
python -m src.models.predict --model lstm
```

```bash
python -m src.routing.router --from bachupally --to charminar --forecast
```

`production.py` retrains the selected model on train + validation and saves
deployable weights, deliberately excluding the test days — those are the only
honest estimate of how the deployed model behaves. `predict.py` turns it into
`seg_id -> speed in 20/40/60 minutes`, which is the interface the router and
dashboard consume.

Sample output, Bachupally → Charminar:

```
fastest route now : 28.3 km, 76m 19s
same trip at free flow: 58m 40s   (traffic is costing 17m 38s)
forecast 60 min ahead:
  this route is predicted to take 66m 32s (9m 46s faster than now)
  routing on the forecast picks a different path: 26.6 km, 63m 29s
```

**Forecasts are only as fresh as the last pipeline run.** The input window is
read from the preprocessed matrix, so a forecast built this morning is a
forecast *of this morning* — an "in 60 minutes" layer silently anchored to
yesterday is worse than none. Every forecast therefore carries `anchor_utc`
and `stale_min`, and the dashboard prints the anchor and warns past 90 minutes.
Refresh with:

```bash
python -m src.data.aggregate --tier core && python -m src.features.graph_dataset --tier core --test-days 2 && python -m src.models.predict --model lstm
```

## Map and routing

```bash
python -m src.viz.congestion_map --route 17.4435,78.3772:17.3616,78.4747
```

```bash
python -m src.routing.router --from bachupally --to charminar --vehicle bike --steps
```

Colour is congestion **ratio** (current ÷ free-flow), never raw speed: a
service road at 25 km/h is flowing freely while a ring road at 25 km/h is
jammed, and raw speed cannot tell those apart.

**Routing uses the opposite graph to the ST-GNN.** The model works on the line
graph (segments are nodes); routing needs intersections as nodes and segments
as weighted edges. Both are derived from `segments.parquet`. Edge weight is
travel *time*, which is what makes the recommended route change with traffic.

Sample output, HITEC City → Charminar:

```
fastest route now : 20.9 km, 45m 54s, 84 segments
same trip at free flow: 40m 56s   (traffic is costing 4m 58s)
traffic-aware routing saves 4m 07s over the free-flow-optimal route
```

Speeds fall back live reading → free-flow baseline → road-class default, so
routing still works over segments the tiles never covered.

## Status

- [x] Tile arithmetic + quota model
- [x] Vector flow tile client
- [x] Road network extraction and segmentation
- [x] Graph construction (line graph, one-way aware)
- [x] Point-query client + collector
- [x] Tiered peak-aware schedule
- [x] City-wide tile collector (verified live)
- [x] Tile -> OSM segment conflation (70% of segments covered, 3.6 m mean offset)
- [x] Speed matrix on a regular time grid
- [x] Free-flow baselines from history
- [x] Feature engineering (cyclical time, per-segment scaling, masked targets)
- [x] LSTM/GRU baseline + persistence / historical-average comparisons
- [x] ST-GNN (bidirectional diffusion conv, no PyG dependency)
- [x] Congestion map (ratio-coloured, route overlay)
- [x] Route engine over live travel times
- [x] Held-out evaluation on whole held-out days
- [x] Web dashboard (FastAPI + Leaflet)
- [x] Full model ladder — 11 models, one evaluation set
- [x] Production model + live per-segment forecasts
- [x] Routing over *predicted* travel times
- [x] Predicted congestion layer on the dashboard

Every component of the original brief is built and verified against live
Hyderabad data. Remaining work is refinement, not construction:

- [ ] Re-run the ladder at ~4 weeks — the graph models are the only ones whose
      sample count still scales with collection
- [ ] Validate the motorcycle `jam_relief` assumption against reality
- [ ] Decide what to do with the 758 isolated graph nodes (11%)

## Notes

- Python 3.14 is likely to be a problem for `torch` / `torch-geometric` wheels.
  A 3.12 virtualenv is the safer base for this project.
