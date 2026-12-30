@echo off
cd /d "%~dp0"
py -m pip install pygame-ce vgamepad pyinstaller
if errorlevel 1 goto fim
if not exist drivers mkdir drivers
if not exist "drivers\ViGEmBus_1.22.0_x64_x86_arm64.exe" curl -fL -o "drivers\ViGEmBus_1.22.0_x64_x86_arm64.exe" https://github.com/nefarius/ViGEmBus/releases/download/v1.22.0/ViGEmBus_1.22.0_x64_x86_arm64.exe
if errorlevel 1 goto fim
if not exist "drivers\HidHide_1.5.230_x64.exe" curl -fL -o "drivers\HidHide_1.5.230_x64.exe" https://github.com/nefarius/HidHide/releases/download/v1.5.230.0/HidHide_1.5.230_x64.exe
if errorlevel 1 goto fim
py -c "import instalador as i, sys; sys.exit(not all(map(i.confere, i.DRIVERS)))"
if errorlevel 1 (echo Os instaladores baixados nao conferem. Apague a pasta drivers e tente de novo. & goto fim)
if exist dist\JoyDeck.exe del dist\JoyDeck.exe
if exist dist\JoyDeck.exe (echo Feche o JoyDeck e tente de novo. & goto fim)
py -m PyInstaller --noconfirm --onefile --noconsole --name JoyDeck --icon icone.ico --add-data "ui.html;." --add-data "drivers;drivers" --collect-all vgamepad --collect-all pygame --hidden-import pygame._sdl2.controller app.py
if errorlevel 1 goto fim
echo.
echo Pronto! O programa esta em dist\JoyDeck.exe
:fim
if "%~1"=="" pause
