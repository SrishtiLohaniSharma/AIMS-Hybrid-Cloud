@echo off
cd /d "%~dp0.."

curl.exe -s -X POST http://127.0.0.1:9090/-/reload
if errorlevel 1 (
  echo Failed to reload Prometheus. Make sure Prometheus is running with --web.enable-lifecycle.
) else (
  echo Prometheus reload requested.
)
pause
