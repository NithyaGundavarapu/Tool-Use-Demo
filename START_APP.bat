@echo off
cd /d "%~dp0"
echo Starting Tool-Use Demo on http://localhost:8503 ...
start http://localhost:8503
.venv\Scripts\streamlit run app.py
pause
