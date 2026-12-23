@echo off
rem Opens A1 laptop control. Start the A1 backend first.
cd /d "%~dp0"
start "" "..\..\backend\.venv\Scripts\pythonw.exe" main.py
