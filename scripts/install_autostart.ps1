# Register the portal to start automatically when you log in.
#
# Without this the collector only runs when you remember to start it, and a
# forecast needs ~2 hours of UNINTERRUPTED polling before it can exist at all
# (8 consecutive 15-minute bins). Sporadic collection produces a permanently
# stale forecast no matter how many times the pipeline is refreshed.
#
# Creates one Scheduled Task under your own user account. No admin rights, no
# system-wide changes. Remove it with: .\scripts\remove_autostart.ps1
#
# ASCII only: Windows PowerShell 5.1 reads .ps1 as ANSI without a BOM.
param([switch]$WithTunnel)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$taskName = "HyderabadTraffic"

if (-not (Test-Path (Join-Path $root ".env"))) {
    throw ".env missing. The collector needs TOMTOM_API_KEY before autostart is useful."
}

$args = if ($WithTunnel) { "-Tunnel" } else { "" }
$cmd  = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$root\scripts\start_all.ps1`" $args"

$action  = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $cmd -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
# Defaults would stop the task on battery and kill it after 3 days; this is
# meant to run indefinitely.
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 5)

Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
    -Settings $settings -Description "Smart Traffic Hyderabad: collector, refresh and portal" | Out-Null

"registered scheduled task: $taskName"
"  runs at logon as $env:USERNAME"
"  tunnel: $(if ($WithTunnel) { 'yes' } else { 'no' })"
""
"start it now without logging out:"
"  Start-ScheduledTask -TaskName $taskName"
"remove it:"
"  .\scripts\remove_autostart.ps1"
