@echo off
title ReviewLens Mobile Emulator
echo ========================================================
echo   Launching ReviewLens Mobile Phone Window Preview
echo ========================================================
echo.
echo Choose which version to preview:
echo   [1] Live GitHub Pages PWA (https://vinayvardhan224.github.io/Reviewlens/)
echo   [2] Local Streamlit Dev Server (http://localhost:8501)
echo.
set /p choice="Enter choice [1 or 2, default is 1]: "

set TARGET_URL=https://vinayvardhan224.github.io/Reviewlens/
if "%choice%"=="2" (
    set TARGET_URL=http://localhost:8501
)

set USER_AGENT="Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Mobile Safari/537.36"

if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" (
    start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --app="%TARGET_URL%" --window-size=412,892 --user-agent=%USER_AGENT%
    exit
)

if exist "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" (
    start "" "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --app="%TARGET_URL%" --window-size=412,892 --user-agent=%USER_AGENT%
    exit
)

echo Neither Google Chrome nor Microsoft Edge was found.
pause
