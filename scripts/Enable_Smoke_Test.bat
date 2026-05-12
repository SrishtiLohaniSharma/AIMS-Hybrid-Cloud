@echo off
cd /d "%~dp0.."

set "DEMO_ID=%DATE%_%TIME%"
set "DEMO_ID=%DEMO_ID:/=-%"
set "DEMO_ID=%DEMO_ID::=-%"
set "DEMO_ID=%DEMO_ID:.=-%"
set "DEMO_ID=%DEMO_ID: =0%"

(
echo groups:
echo   - name: aims_smoke_test
echo     rules:
echo       - alert: AIMSPipelineSmokeTest
echo         expr: vector(1^)
echo         for: 0s
echo         labels:
echo           severity: test
echo           environment: local
echo           remediation: none
echo           demo_id: "%DEMO_ID%"
echo         annotations:
echo           summary: "AIMS pipeline smoke test"
echo           description: "Temporary alert used to verify Prometheus to Alertmanager to listener delivery."
) > configs\smoke_rules.yml

echo AIMS smoke test alert enabled with demo_id=%DEMO_ID%.
echo Requesting Prometheus config reload...
curl.exe -s -X POST http://127.0.0.1:9090/-/reload >nul
if errorlevel 1 (
  echo Prometheus reload failed. Restart Prometheus or run scripts\Reload_Prometheus_Config.bat.
) else (
  echo Prometheus reload requested.
)
pause
