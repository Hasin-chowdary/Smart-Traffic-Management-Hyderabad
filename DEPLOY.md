# Deploying the portal

Three processes have to run for the portal to be fully live:

| process | what breaks without it |
|---|---|
| `tile_collector` | traffic stops updating; the map freezes at the last poll |
| `refresh` | the map still updates, but forecasts stay pinned to their last run |
| `uvicorn` | nothing is served |

`scripts/start_all.ps1` (Windows) and `scripts/start_all.sh` (Linux) start all
three and write to `logs/`.

---

## Option A — public URL from your own machine (free, ~2 minutes)

Best for a demo, a viva, or sending a link to a supervisor.

```powershell
.\scripts\start_all.ps1 -Tunnel
```

That starts the three services and prints a `https://….trycloudflare.com`
address reachable from anywhere.

**Limits, plainly:** the URL changes each time `cloudflared` restarts, it is
served from your laptop so it is up only while the machine is, and there is no
authentication — anyone with the link can use it. Fine for a demo; do not post
it publicly.

### If the tunnel keeps dropping

```
ERR failed to serve tunnel connection  ip=2606:4700:a8::3
INF Retrying connection in up to 1m4s
```

An IPv6 edge address in that error means the network's IPv6 path is broken.
cloudflared keeps selecting IPv6 edges, the control stream dies in a loop, and
the hostname never stays registered — the URL resolves to nothing. Pin it to
IPv4:

```bash
cloudflared tunnel --url http://localhost:8000 --edge-ip-version 4 --protocol http2
```

`start_all.ps1 -Tunnel` already passes these. The same broken IPv6 path also
shows up as `getaddrinfo failed` in collector logs.

### A permanent address (still free)

A free Cloudflare account plus a *named* tunnel gives a fixed hostname on a
domain you control. Still served from your machine.

```bash
cloudflared tunnel login
cloudflared tunnel create hyd-traffic
cloudflared tunnel route dns hyd-traffic traffic.<your-domain>
cloudflared tunnel run --url http://localhost:8000 hyd-traffic
```

---

## Option B — always-on server (free, a few hours)

Use this only if the portal must stay up when your laptop is off.

**Oracle Cloud Always Free** is the one free tier that actually fits: ARM VM,
4 cores / 24 GB RAM, 200 GB storage, free indefinitely rather than for a trial
period. Google Cloud's always-free `e2-micro` has 1 GB RAM — conflation alone
peaks above that, so it will not work without reworking the pipeline.

Render, Railway, Vercel and similar free tiers **cannot host this**: they spin
down when idle, and a sleeping instance collects no traffic. This is not a web
app, it is three long-running processes.

### Step 1 — provision the VM (you, ~20 min)

Oracle Cloud → Compute → Instances → Create.

- Shape: **VM.Standard.A1.Flex**, 4 OCPU / 24 GB (the Always Free allowance)
- Image: **Ubuntu 22.04 or 24.04**
- Save the SSH private key it offers — it is the only copy

Free ARM capacity is often exhausted in popular regions; if creation fails with
an out-of-capacity error, retry later or pick another availability domain.

### Step 2 — build the bundle (~1 min)

```powershell
.\scripts\make_bundle.ps1
```

Produces `deploy_bundle.zip`, **36.7 MB**: code, config, road graph, conflation
mapping, free-flow baselines and the trained model. `data/raw/` is deliberately
excluded — 257 MB of poll history the server has no use for, since it starts
collecting its own immediately. The API key is *not* bundled either; it goes on
the server as its own `.env`.

### Step 3 — install (~10 min)

```bash
scp deploy_bundle.zip ubuntu@<server-ip>:~/
ssh ubuntu@<server-ip>
unzip deploy_bundle.zip -d smart-traffic && cd smart-traffic
cp .env.example .env      # paste TOMTOM_API_KEY, set PORTAL_USER / PORTAL_PASS
bash scripts/server_setup.sh
```

`server_setup.sh` installs Python, builds the venv, fetches CPU-only torch, and
registers `hyd-collector`, `hyd-refresh` and `hyd-portal` as systemd services
with `Restart=always`, so they survive both crashes and reboots.

```bash
systemctl status hyd-portal
journalctl -u hyd-collector -f
```

### The one real risk

Oracle's free tier is **ARM (aarch64)**, and this stack has not been run on ARM.
`numpy`, `pandas`, `torch` and `shapely` all publish aarch64 wheels, so it
should install cleanly — but `geopandas`/`pyogrio` occasionally need building
from source there, which is why `build-essential` is installed up front. If a
wheel is missing, the failure will be loud and at install time, not silent.

### Authentication

Set `PORTAL_USER` and `PORTAL_PASS` in `.env` before exposing anything. With
both set, every route — API included — requires HTTP Basic credentials; with
either blank the portal stays open, which is what you want locally and never
want on a public address.

Then either add an ingress rule for port 8000 in the Oracle security list, or
run `cloudflared` on the VM so the port is never exposed at all.

---

## Keeping the model current

Deployment does not retrain anything. The server serves whatever model was
copied to it. To fold in newly collected data:

```bash
python -m src.models.production --model lstm    # ~25 min
python -m src.models.predict --model lstm
```

Worth doing every few weeks, and worth re-running the full ladder
(`python -m src.models.benchmark`) at around the four-week mark — the graph
models are the only ones whose sample count still grows with collection time.
