# Remove the logon autostart registered by install_autostart.ps1.
# Does not stop anything already running; use stop_all.ps1 for that.
$taskName = "HyderabadTraffic"
if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    "removed scheduled task: $taskName"
} else {
    "no scheduled task named $taskName"
}
