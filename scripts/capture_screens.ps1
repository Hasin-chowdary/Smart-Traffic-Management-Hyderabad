# Capture screenshots of the running portal for the project report.
#
# Uses headless Edge, which ships with Windows, so no extra browser download.
# The portal must already be running on the given port.
#
# ASCII only: Windows PowerShell 5.1 reads .ps1 as ANSI without a BOM.
param([int]$Port = 8000, [string]$OutDir = "docs/screens")

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

$edge = @("C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
          "C:\Program Files\Microsoft\Edge\Application\msedge.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { throw "Microsoft Edge not found; cannot capture screenshots." }

try { $null = Invoke-WebRequest "http://localhost:$Port/api/status" -UseBasicParsing -TimeoutSec 15 }
catch { throw "Portal is not responding on port $Port. Start it with scripts\start_all.ps1" }

if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory $OutDir -Force | Out-Null }

# Each shot loads a small page that drives the dashboard into the wanted state
# before the screenshot is taken. virtual-time-budget lets the map tiles and
# API calls finish first.
$shots = @(
    @{ name = "01_dashboard"; url = "http://localhost:$Port/"; wait = 15000 },
    @{ name = "02_forecast";  url = "http://localhost:$Port/static/_shot_forecast.html"; wait = 22000 },
    @{ name = "03_route";     url = "http://localhost:$Port/static/_shot_route.html";    wait = 28000 }
)

foreach ($s in $shots) {
    $path = Join-Path (Resolve-Path $OutDir) "$($s.name).png"
    if (Test-Path $path) { Remove-Item $path -Force }
    # Edge logs a benign task-manager warning to stderr on every headless run.
    # Without relaxing ErrorActionPreference, PowerShell promotes that to a
    # terminating error and the capture aborts even though it succeeded.
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $edge --headless=new --disable-gpu --hide-scrollbars `
            --window-size=1500,950 `
            --virtual-time-budget=$($s.wait) `
            --screenshot="$path" $s.url *>&1 | Out-Null
    $ErrorActionPreference = $old
    if (Test-Path $path) {
        "  {0,-14} {1,6:N0} KB" -f $s.name, ((Get-Item $path).Length / 1KB)
    } else {
        "  {0,-14} FAILED" -f $s.name
    }
}
