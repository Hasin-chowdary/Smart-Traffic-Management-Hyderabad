# Start the three processes the live portal needs, on Windows.
#
#   collector  polls TomTom on the tiered schedule
#   refresh    keeps forecasts current (the map updates without it; forecasts do not)
#   portal     serves the dashboard and API
#
# Add -Tunnel to also publish a public URL via Cloudflare.
#
# NOTE: ASCII only. Windows PowerShell 5.1 reads .ps1 as ANSI unless the file
# has a BOM, so any non-ASCII character here becomes mojibake and breaks the
# parser with confusing "unexpected token" errors.
param([int]$Port = 8000, [switch]$Tunnel)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py))    { throw "venv missing. Run: py -3.12 -m venv .venv" }
if (-not (Test-Path ".env")) { throw ".env missing. The collector needs TOMTOM_API_KEY" }
if (-not (Test-Path "logs")) { New-Item -ItemType Directory logs | Out-Null }

function Start-Detached($name, $match, $argList) {
    $running = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like "*$match*" }
    if ($running) {
        "  {0,-10} already running (pid {1})" -f $name, ($running.ProcessId -join ',')
        return
    }
    $p = Start-Process -FilePath $py -ArgumentList $argList -PassThru -WindowStyle Hidden `
         -RedirectStandardOutput "logs\$name.log" -RedirectStandardError "logs\$name.err"
    "  {0,-10} started (pid {1}) -> logs\{0}.log" -f $name, $p.Id
}

"starting services:"
Start-Detached "collector" "tile_collector" @("-u","-m","src.data.tile_collector")
Start-Detached "refresh"   "src.refresh"    @("-u","-m","src.refresh","--loop")
Start-Detached "portal"    "uvicorn"        @("-u","-m","uvicorn","src.api.main:app","--host","0.0.0.0","--port","$Port")

Start-Sleep -Seconds 4
""
"portal:  http://localhost:$Port"

if ($Tunnel) {
    $cf = "C:\Program Files (x86)\cloudflared\cloudflared.exe"
    if (Test-Path $cf) {
        if (Get-Process cloudflared -ErrorAction SilentlyContinue) {
            "tunnel already running; see logs\tunnel.log"
        } else {
            Remove-Item "logs\tunnel.log" -ErrorAction SilentlyContinue
            # --edge-ip-version 4: cloudflared otherwise picks IPv6 edge
            # addresses, and on a network with a broken IPv6 path the control
            # stream drops in a loop and the hostname never stays registered.
            Start-Process -FilePath $cf -WindowStyle Hidden `
                -ArgumentList @("tunnel","--url","http://localhost:$Port","--no-autoupdate",
                                "--edge-ip-version","4","--protocol","http2") `
                -RedirectStandardError "logs\tunnel.log" | Out-Null
            $url = $null
            foreach ($i in 1..15) {
                Start-Sleep -Seconds 3
                $m = Select-String -Path "logs\tunnel.log" `
                     -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' `
                     -AllMatches -ErrorAction SilentlyContinue
                if ($m) { $url = $m.Matches[0].Value; break }
            }
            if ($url) { "public:  $url" } else { "tunnel starting. Check logs\tunnel.log" }
        }
    } else {
        "cloudflared not installed. Run: winget install --id Cloudflare.cloudflared"
    }
}
""
"stop:    .\scripts\stop_all.ps1"
