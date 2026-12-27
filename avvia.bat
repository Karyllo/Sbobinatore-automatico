@echo off
rem Avvio su Windows: doppio clic, oppure dal terminale:
rem   avvia.bat               trascrive con Gemini
rem   avvia.bat whisper-gpu   trascrive sul computer, con scheda NVIDIA
rem   avvia.bat whisper       trascrive sul computer, senza scheda
rem La prima volta installa uv, che porta Python e tutto il resto.
chcp 65001 >nul
cd /d "%~dp0"
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul
if errorlevel 1 (
    echo Primo avvio: preparo il necessario, serve internet...
    powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
)
if "%~1"=="" (
    uv run main.py
) else (
    uv run --extra %~1 main.py --whisper
)
echo.
pause
