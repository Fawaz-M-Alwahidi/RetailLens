@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto failed
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto failed
".venv\Scripts\python.exe" -m streamlit run app\app.py --server.address=127.0.0.1 --browser.serverAddress=localhost --browser.gatherUsageStats=false
if errorlevel 1 goto failed
exit /b 0
:failed
echo RetailLens could not start. Check the error above.
pause
exit /b 1
