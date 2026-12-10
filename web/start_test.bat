@echo off
rem Serves this folder at http://localhost:8000 (this laptop only) and opens the
rem Bluetooth test page in Chrome (or Edge), whatever the default browser is.
rem Firefox can't be used: it has no Web Bluetooth.
rem Close this window to stop the server.
cd /d "%~dp0"
set "URL=http://localhost:8000/bluetooth_test.html"
set "BROWSER="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "BROWSER=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "BROWSER=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set "BROWSER=%LocalAppData%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" set "BROWSER=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if defined BROWSER (
    start "" "%BROWSER%" "%URL%"
) else (
    echo Chrome or Edge not found. Open %URL% in Chrome or Edge yourself.
)
python -m http.server 8000 --bind 127.0.0.1
