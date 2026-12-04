# Windows PowerShell 5.1; Python 3.10, PySide6 ve PyInstaller gerektirir.
# Varsayılan durumda yazılım indirmez; -InstallPyInstaller seçilirse pip kullanır.
# -IncludeFFmpeg seçeneği, C:\ffmpeg\bin altındaki iki aracı EXE klasörüne ekler.
param(
    [switch]$InstallPyInstaller,
    [switch]$IncludeFFmpeg
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
Write-Host 'S.b EDITOR V5.42 - Windows EXE Derlemesi'
& py -3.10 --version
if ($LASTEXITCODE -ne 0) { throw 'Python 3.10 bulunamadı.' }
& py -3.10 -c 'import PySide6; from PySide6.QtMultimedia import QMediaPlayer; import PIL' 
if ($LASTEXITCODE -ne 0) { throw 'PySide6/Multimedia veya Pillow eksik.' }
& py -3.10 -m pip show pyinstaller *> $null
if ($LASTEXITCODE -ne 0) {
    if (-not $InstallPyInstaller) {
        throw 'PyInstaller eksik. Kurmak için: .\BUILD_WINDOWS_EXE.ps1 -InstallPyInstaller'
    }
    & py -3.10 -m pip install 'pyinstaller>=6.15,<7'
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller kurulamadı.' }
}
$argsList = @('--noconfirm','--clean','--onedir','--windowed',
    '--name','SBEditor',
    '--icon','assets/editor_icon.ico',
    '--add-data','assets/editor_icon.png;assets',
    '--add-data','assets/splash.png;assets',
    '--collect-submodules','PySide6.QtMultimedia',
    '--collect-submodules','PySide6.QtMultimediaWidgets',
    'run_studio.py')
if ($IncludeFFmpeg) {
    foreach ($name in @('ffmpeg.exe','ffprobe.exe')) {
        $file = Join-Path 'C:\ffmpeg\bin' $name
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
            throw "Paketlenecek araç bulunamadı: $file"
        }
        $argsList = @('--add-binary',"${file};.") + $argsList
    }
    Write-Warning 'FFmpeg dağıtımında kullanılan build lisanslarını ve ilgili telif bildirimlerini eklemelisin.'
}
& py -3.10 -m PyInstaller @argsList
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller derlemesi başarısız.' }
$exe = Join-Path $PSScriptRoot 'dist\SBEditor\SBEditor.exe'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
    throw "EXE oluşturulmadı: $exe"
}
Write-Host "EXE hazır: $exe"
Write-Host 'Not: Test edilmediği sürece kullanıcıya dağıtıma hazır olduğunu varsayma.'
Write-Host 'FFmpeg eklenmediyse C:\ffmpeg\bin veya PATH üzerinde gerekli.'

