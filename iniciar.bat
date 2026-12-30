@echo off
cd /d "%~dp0"
py -m pip install pygame-ce vgamepad
if errorlevel 1 goto fim
py app.py
:fim
pause
