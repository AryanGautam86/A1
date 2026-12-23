@echo off
title A1
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo A1 is not set up on this computer yet. README.md shows the steps.
  pause
  exit /b 1
)
"backend\.venv\Scripts\python.exe" "backend\scripts\start.py"
if errorlevel 1 pause
