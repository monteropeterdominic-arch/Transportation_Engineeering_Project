@echo off
REM One-click run on Windows: needs Python 3.9+ and Eclipse SUMO (SUMO_HOME set) or "pip install eclipse-sumo"
cd /d "%~dp0"
python -m pip install --quiet scipy matplotlib
python run_tia.py %* > run_log.txt 2>&1
python tools\build_dashboard.py >> run_log.txt 2>&1
echo Done. See results\ and open index.html
pause
