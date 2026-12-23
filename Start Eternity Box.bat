@echo off
title Eternity Box - DO NOT CLOSE THIS WINDOW
cd /d "%~dp0"
netstat -ano | findstr /r /c:":8501 .*LISTENING" >nul
if not errorlevel 1 (
  start "" http://localhost:8501
  exit /b
)
echo.
echo   Eternity Box is starting. The page opens by itself.
echo   DO NOT CLOSE THIS WINDOW while you use the website.
echo.
".venv\Scripts\python.exe" -m streamlit run app\dashboard.py --server.address 0.0.0.0 --browser.serverAddress localhost --server.port 8501 --server.headless false
echo.
echo   The website stopped. Take a picture of this window and send it to Claude.
pause
