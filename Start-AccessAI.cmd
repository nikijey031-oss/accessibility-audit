@echo off
setlocal
cd /d "%~dp0" || goto failed
if not exist "venv\Scripts\python.exe" (
    py -3 -m venv venv || python -m venv venv || goto failed
)
"venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
"venv\Scripts\python.exe" -m playwright install chromium || goto failed
"venv\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Setup stopped. Check the message above. Python 3.12 is recommended.
pause
exit /b 1
