@echo off
cd /d "%~dp0.."

echo Starting AIMS listener on http://127.0.0.1:5000/webhook ...
start "AIMS Listener" cmd /k python -u -m aims.app

echo Starting local Alertmanager on http://127.0.0.1:9094 ...
start "AIMS Alertmanager" cmd /k tools\alertmanager-0.32.0.windows-amd64\alertmanager.exe --config.file=configs\alertmanager.yml --web.listen-address=127.0.0.1:9094 --storage.path=data\alertmanager

echo Starting local Prometheus on http://127.0.0.1:9090 ...
start "AIMS Prometheus" cmd /k tools\prometheus-3.11.2.windows-amd64\prometheus.exe --config.file=configs\prometheus.yml --storage.tsdb.path=data\prometheus --web.enable-lifecycle

echo.
echo AIMS local stack launch requested.
echo Listener:     http://127.0.0.1:5000/webhook
echo Alertmanager: http://127.0.0.1:9094
echo Prometheus:   http://127.0.0.1:9090
pause
