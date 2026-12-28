# Runs the overdue check every 15 minutes with Windows Task Scheduler.
#
# Start it:  powershell -ExecutionPolicy Bypass -File scripts\schedule_check.ps1
# Stop it:   powershell -ExecutionPolicy Bypass -File scripts\schedule_check.ps1 -Remove
#
# The task runs only while you are logged in to Windows and the computer is awake.
param([switch]$Remove)

$ErrorActionPreference = 'Stop'
$taskName = 'Smart IT Helpdesk overdue check'

if ($Remove) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    Write-Output "Removed: $taskName"
    return
}

$projectFolder = Split-Path $PSScriptRoot -Parent
# pythonw is Python without a window, so nothing pops up every 15 minutes.
$python = Join-Path $projectFolder '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $python)) { throw "Cannot find $python. Create the virtual environment first." }

$action = New-ScheduledTaskAction -Execute $python -Argument '-m scripts.check_overdue --log' -WorkingDirectory $projectFolder
# Counting from midnight makes it run at 00, 15, 30 and 45 minutes past each hour.
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).Date -RepetitionInterval (New-TimeSpan -Minutes 15)
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 5)

# -Force replaces the task if it is already there, so this is safe to run again.
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null

Write-Output "Scheduled: $taskName, every 15 minutes."
Write-Output "Log file: $(Join-Path $projectFolder 'logs\check_overdue.log')"
