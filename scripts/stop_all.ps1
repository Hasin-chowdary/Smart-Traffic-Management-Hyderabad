# Stop everything started by start_all.ps1.
Set-Location (Split-Path $PSScriptRoot -Parent)

$patterns = @{
    collector = "src.data.tile_collector"
    refresh   = "src.refresh"
    portal    = "uvicorn"
}
foreach ($name in $patterns.Keys) {
    $procs = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like "*$($patterns[$name])*" }
    if ($procs) {
        $procs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
        "  $name stopped (pid $($procs.ProcessId -join ','))"
    } else { "  $name not running" }
}
$cf = Get-Process cloudflared -ErrorAction SilentlyContinue
if ($cf) { $cf | Stop-Process -Force; "  tunnel stopped" }
