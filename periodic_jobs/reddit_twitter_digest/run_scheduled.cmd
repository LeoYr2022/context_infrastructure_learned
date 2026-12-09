@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
set "MODE=%~1"
if "%MODE%"=="" set "MODE=draft"

set "LOG_DIR=%SCRIPT_DIR%logs"
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
set "LOG_FILE=%LOG_DIR%\task.log"

rem Rotate task.log if it exceeds 2 MB (2097152 bytes)
if exist "%LOG_FILE%" (
    for %%A in ("%LOG_FILE%") do (
        if %%~zA GTR 2097152 (
            move /Y "%LOG_FILE%" "%LOG_DIR%\task.log.old" >nul 2>&1
        )
    )
)

>> "%LOG_FILE%" 2>&1 (
    echo ============================================================
    echo [%DATE% %TIME%] Launching RedditTwitterDigest mode=%MODE%
    python --version
    agy --version
    python "%SCRIPT_DIR%digest.py" run --mode %MODE%
)
set "RC=%ERRORLEVEL%"
>> "%LOG_FILE%" echo [%DATE% %TIME%] Finished with exit code %RC%
exit /b %RC%
