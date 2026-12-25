@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (set "PY=python") else (set "PY=py -3")
%PY% -m pip install pyinstaller
if errorlevel 1 goto :end
%PY% -m PyInstaller --noconfirm --onefile --windowed --name API-Scout app.py
:end
pause
