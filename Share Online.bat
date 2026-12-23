@echo off
title Eternity Box - PUBLIC LINK - closing this window stops the link
cd /d "%~dp0"
netstat -ano | findstr /r /c:":8501 .*LISTENING" >nul
if errorlevel 1 (
  echo.
  echo   Open "Start Eternity Box" first, then open this file again.
  echo.
  pause
  exit /b
)
if not exist "tools\cloudflared.exe" (
  echo.
  echo   First time only: this downloads cloudflared.exe, 56 MB,
  echo   from Cloudflare's official page on github.com.
  echo   Press any key to download, or close this window to cancel.
  pause >nul
  if not exist tools mkdir tools
  curl.exe -fL -o "tools\cloudflared.part" https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe
  if errorlevel 1 (
    echo.
    echo   The download failed. Check the internet and try again.
    pause
    exit /b
  )
  move /y "tools\cloudflared.part" "tools\cloudflared.exe" >nul
)
echo.
echo   Making the public link. Wait 20 seconds, then refresh the Home page
echo   of the website: the code to scan is at the bottom.
echo.
echo   CLOSE THIS WINDOW to stop the public link.
echo.
"tools\cloudflared.exe" tunnel --no-autoupdate --metrics 127.0.0.1:20241 --url http://localhost:8501
echo.
echo   The public link stopped. If you did not stop it, send a picture of this window.
pause
