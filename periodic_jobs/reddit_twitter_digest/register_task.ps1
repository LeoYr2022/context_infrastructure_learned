param(
    [ValidateSet("now", "draft", "next-free-slot")]
    [string]$Mode = "draft",
    [string]$Time = "",
    [int]$IntervalDays = 0,
    [switch]$Unregister
)

$TaskName = "RedditTwitterDigest"
$LegacyTaskName = "RedditDailyTwitterDigest"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ConfigPath = Join-Path $ScriptDir "config.json"
$LauncherCmd = Join-Path $ScriptDir "run_scheduled.cmd"
$LogDir = Join-Path $ScriptDir "logs"
$LogFile = Join-Path $LogDir "task.log"

if ($Unregister) {
    foreach ($name in @($TaskName, $LegacyTaskName)) {
        Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
    }
    Write-Host "Unregistered scheduled task: $TaskName"
    exit 0
}

$Config = Get-Content $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
if ([string]::IsNullOrWhiteSpace($Time)) {
    $Time = if ($Config.schedule_time_local) { [string]$Config.schedule_time_local } else { "08:30" }
}
if ($IntervalDays -le 0) {
    $IntervalDays = if ($Config.schedule_interval_days) { [int]$Config.schedule_interval_days } else { 3 }
}

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir | Out-Null
}

$CmdArg = "/c `"`"$LauncherCmd`" $Mode`""

try {
    $Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument $CmdArg -WorkingDirectory $ScriptDir
    $Trigger = New-ScheduledTaskTrigger -Daily -DaysInterval $IntervalDays -At $Time
    $Settings = New-ScheduledTaskSettingsSet `
        -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit (New-TimeSpan -Minutes 15)
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force -ErrorAction Stop | Out-Null
    Write-Host "Registered scheduled task '$TaskName' every $IntervalDays days at $Time (mode: $Mode, timeout: 15m)."
} catch {
    Write-Warning "Register-ScheduledTask failed ($($_.Exception.Message)); falling back to schtasks.exe..."
    $SchCmd = "`"$LauncherCmd`" $Mode"
    schtasks.exe /Create /SC DAILY /MO $IntervalDays /ST $Time /TN $TaskName /TR $SchCmd /F | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "schtasks.exe /Create failed with exit code $LASTEXITCODE"
    }
    Write-Host "Registered scheduled task '$TaskName' via schtasks.exe every $IntervalDays days at $Time (mode: $Mode)."
}
Write-Host "Launcher: $LauncherCmd"
Write-Host "Logs: $LogFile"
