@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m streamlit run history_update.py --server.address 127.0.0.1 --server.port 8504 --browser.gatherUsageStats false
