# Package what a server needs to run the portal, and nothing else.
#
# data/raw/ is deliberately excluded: it is ~260 MB of poll history the server
# has no use for. It collects its own from the moment it starts.
param([string]$Out = "deploy_bundle.zip")

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

$need = @(
    "data/network/segments.parquet",
    "data/network/tile_to_segment.parquet",
    "data/network/tile_roads.parquet",
    "data/network/freeflow.parquet",
    "data/processed/production_lstm_core.pt",
    "data/processed/graph_dataset_core.npz"
)
$code = @("src", "config", "scripts", "requirements.txt", "requirements-ml.txt",
          "README.md", "DEPLOY.md")

$missing = $need | Where-Object { -not (Test-Path $_) }
if ($missing) { throw "missing required files:`n  $($missing -join "`n  ")" }

$stage = Join-Path $env:TEMP "hyd_deploy_$(Get-Random)"
New-Item -ItemType Directory $stage | Out-Null
try {
    foreach ($f in $need) {
        $dst = Join-Path $stage $f
        New-Item -ItemType Directory (Split-Path $dst -Parent) -Force | Out-Null
        Copy-Item $f $dst
    }
    foreach ($c in $code) {
        if (Test-Path $c) { Copy-Item $c (Join-Path $stage $c) -Recurse -Force }
    }
    # Strip caches and any stray raw data that slipped in with src/.
    Get-ChildItem $stage -Recurse -Directory -Include __pycache__,.ipynb_checkpoints |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

    # The API key is NOT bundled. It goes on the server as its own .env so the
    # secret never travels inside a file that might get shared or committed.
    @"
# Fill this in on the server. Never commit or share it.
TOMTOM_API_KEY=

# Set both to require HTTP Basic auth on every route, including the API.
# Leave blank only if the portal is not reachable from the internet.
PORTAL_USER=
PORTAL_PASS=
"@ | Set-Content (Join-Path $stage ".env.example") -Encoding utf8

    if (Test-Path $Out) { Remove-Item $Out -Force }
    Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $Out
} finally {
    Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
}

$mb = [math]::Round((Get-Item $Out).Length / 1MB, 1)
"bundle: $Out  ($mb MB)"
""
"next:"
"  scp $Out ubuntu@<server-ip>:~/"
"  ssh ubuntu@<server-ip>"
"  unzip $Out -d smart-traffic && cd smart-traffic"
"  cp .env.example .env    # then paste your TomTom key and pick a password"
"  bash scripts/server_setup.sh"
