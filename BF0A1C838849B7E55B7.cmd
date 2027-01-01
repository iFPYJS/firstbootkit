@echo off
chcp 65001 >nul
setlocal
set "FB=D:\WorkBuddy\FirPE\FirstBootKit"
set "PY=C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe"
if not exist "%PY%" set "PY=py"
cd /d "%FB%"
"%PY%" firpe_bake_tool.py
pause
