@echo off
cd /d "%~dp0"
call construir_exe.bat semPausa
if not exist dist\JoyDeck.exe goto fim
call :achar
if not defined ISCC (
  echo Instalando o Inno Setup, que monta o instalador...
  winget install -e --id JRSoftware.InnoSetup --accept-package-agreements --accept-source-agreements
  call :achar
)
if not defined ISCC (echo Nao achei o Inno Setup. Instale em https://jrsoftware.org/isdl.php e rode de novo. & goto fim)
"%ISCC%" instalador.iss
if errorlevel 1 goto fim
echo.
echo Pronto! O instalador esta em instalador\JoyDeck-Instalar.exe
:fim
pause
exit /b

:achar
set "ISCC="
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6" "%ProgramFiles%\Inno Setup 6" "%LOCALAPPDATA%\Programs\Inno Setup 6") do if exist "%%~P\ISCC.exe" set "ISCC=%%~P\ISCC.exe"
exit /b
