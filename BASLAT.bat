@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
where py >nul 2>&1
if errorlevel 1 (
    echo Python baslaticisi bulunamadi. Python 3.10 kurun.
    pause
    exit /b 1
)
py -3.10 run_studio.py
if errorlevel 1 (
    echo.
    echo Uygulama baslamadi. Once KUR.bat dosyasini calistirin.
    pause
    exit /b 1
)
