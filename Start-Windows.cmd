@echo off
setlocal
cd /d "%~dp0"
where ffmpeg >nul 2>nul
if errorlevel 1 goto noffmpeg
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 goto altpython
py -3.12 -m venv .venv
if not errorlevel 1 goto deps
:altpython
python -c "import sys;sys.exit(0 if sys.version_info[:2]==(3,12) else 1)"
if errorlevel 1 goto nopython
python -m venv .venv
if errorlevel 1 goto fail
:deps
if exist ".venv\studio-v01-ready" goto launch
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo ready> ".venv\studio-v01-ready"
:launch
echo Tedim Voice Studio - open http://127.0.0.1:8765
echo Close with Ctrl+C. This window must stay open.
start "" /b powershell.exe -NoProfile -Command "Start-Sleep -Seconds 3; Start-Process 'http://127.0.0.1:8765'"
".venv\Scripts\python.exe" -m uvicorn studio:app --host 127.0.0.1 --port 8765 --workers 1
if errorlevel 1 goto fail
exit /b 0
:nopython
echo Install Python 3.12 and reopen this window.
echo winget install --id Python.Python.3.12 -e
goto fail
:noffmpeg
echo Install FFmpeg and reopen this window.
echo winget install --id Gyan.FFmpeg -e
:fail
echo See Tedim-Voice-Guide-MM.md for instructions.
pause
exit /b 1
