@echo off
cd /d "%~dp0.."

copy /Y configs\smoke_rules.disabled.yml configs\smoke_rules.yml >nul
echo AIMS smoke test alert disabled.
echo Requesting Prometheus config reload...
curl.exe -s -X POST http://127.0.0.1:9090/-/reload >nul
if errorlevel 1 (
  echo Prometheus reload failed. Restart Prometheus or run scripts\Reload_Prometheus_Config.bat.
) else (
  echo Prometheus reload requested.
)
pause
