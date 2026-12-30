@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (python er_unstick.py %*) else (py -3 er_unstick.py %*)
echo.
pause
