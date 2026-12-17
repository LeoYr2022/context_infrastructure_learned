#requires -Version 5.1
# Start the LLMRelay shim in the background (no console window). Idempotent.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$venvPyw = Join-Path $root '.venv\Scripts\pythonw.exe'
$venvPy  = Join-Path $root '.venv\Scripts\python.exe'
$shim    = Join-Path $PSScriptRoot 'shim.py'

if (Get-NetTCPConnection -LocalPort 8317 -State Listen -ErrorAction SilentlyContinue) {
    Write-Host 'shim already running on 127.0.0.1:8317'
    exit 0
}

if (Test-Path $venvPy) {
    Start-Process -FilePath $venvPy -ArgumentList "`"$shim`"" -WindowStyle Hidden -WorkingDirectory $PSScriptRoot
} elseif (Test-Path $venvPyw) {
    Start-Process -FilePath $venvPyw -ArgumentList "`"$shim`"" -WorkingDirectory $PSScriptRoot
} else {
    throw "workspace .venv python not found: $venvPy"
}
Start-Sleep -Seconds 2
try {
    $h = Invoke-RestMethod -Uri 'http://127.0.0.1:8317/healthz' -TimeoutSec 10
    Write-Host "shim up: $($h | ConvertTo-Json -Compress)"
} catch {
    Write-Warning "shim health check failed: $($_.Exception.Message)"
    exit 1
}
