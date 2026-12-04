@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
echo S.b Editor V5.42 - ilk kurulum
py -3.10 -m pip install --upgrade pip
if errorlevel 1 goto fail
py -3.10 -m pip install -r requirements.txt
if errorlevel 1 goto fail
where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo.
    echo DIKKAT: FFmpeg PATH icinde bulunamadi.
    echo FFmpeg ve FFprobe yukleyip C:\ffmpeg\bin klasorunu PATH'e ekleyin.
)
where ffprobe >nul 2>&1
if errorlevel 1 echo DIKKAT: FFprobe gerekli.
echo.
where tesseract >nul 2>&1
if errorlevel 1 (
    if not exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" echo DIKKAT: Kill algilama icin Tesseract OCR 5 ve eng dil dosyasi kurun. README_ILK_BAKIS.md dosyasina bakin.
)
for %%G in (Genel PUBG Fortnite Valorant CS2 COD "Free Fire") do if not exist "%USERPROFILE%\SBEditor\sound_templates\%%~G" mkdir "%USERPROFILE%\SBEditor\sound_templates\%%~G"
if not exist "%USERPROFILE%\SBEditor\sfx" mkdir "%USERPROFILE%\SBEditor\sfx"
if not exist "%USERPROFILE%\SBEditor\music" mkdir "%USERPROFILE%\SBEditor\music"
echo Kurulum tamamlandi. BASLAT.bat ile baslatabilirsiniz.
pause
exit /b 0
:fail
echo Kurulum basarisiz. Internet veya Python surumunu kontrol edin.
pause
exit /b 1
