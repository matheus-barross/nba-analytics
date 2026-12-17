@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Ambiente Python nao encontrado. Consulte o README para configurar a .venv.
  pause
  exit /b 1
)
echo Abrindo o atualizador local do NBA Analytics...
".venv\Scripts\python.exe" -m streamlit run update_app.py --server.address 127.0.0.1 --server.port 8503 --browser.gatherUsageStats false
if errorlevel 1 pause
