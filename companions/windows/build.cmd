@echo off
rem Makes "A1 laptop.exe", the one file that friends download. Needs Python with
rem   pip install -r requirements.txt pyinstaller
rem Give that Python as the first word, for example: build.cmd C:\build\Scripts\python.exe
cd /d "%~dp0"
set PY=%1
if "%PY%"=="" set PY=python
"%PY%" -m PyInstaller --noconfirm --onefile --windowed --name "A1 laptop" ^
  --collect-submodules winrt --collect-submodules pycaw --hidden-import comtypes.stream ^
  --distpath dist --workpath build --specpath build main.py
