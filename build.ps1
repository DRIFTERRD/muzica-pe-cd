# Construiește „Muzica pe CD” într-un folder gata de copiat (dist\Muzica pe CD).
# Descarcă programele ajutătoare din sursele lor oficiale, dacă lipsesc din bin\.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
Set-Location $PSScriptRoot

python -m pip install --quiet pyinstaller comtypes

$bin = Join-Path $PSScriptRoot "bin"
$tmp = Join-Path $env:TEMP "muzica-pe-cd-deps"
New-Item -ItemType Directory -Force $bin, $tmp | Out-Null

if (-not (Test-Path "$bin\yt-dlp.exe")) {
    Write-Host "Descarc yt-dlp..."
    Invoke-WebRequest "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe" -OutFile "$bin\yt-dlp.exe"
}
if (-not (Test-Path "$bin\ffmpeg.exe") -or -not (Test-Path "$bin\ffprobe.exe")) {
    Write-Host "Descarc FFmpeg..."
    Invoke-WebRequest "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip" -OutFile "$tmp\ffmpeg.zip"
    Expand-Archive "$tmp\ffmpeg.zip" "$tmp\ffmpeg" -Force
    Get-ChildItem "$tmp\ffmpeg" -Recurse -Include ffmpeg.exe, ffprobe.exe | Copy-Item -Destination $bin
}
if (-not (Test-Path "$bin\deno.exe")) {
    Write-Host "Descarc Deno..."
    Invoke-WebRequest "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip" -OutFile "$tmp\deno.zip"
    Expand-Archive "$tmp\deno.zip" "$tmp\deno" -Force
    Copy-Item "$tmp\deno\deno.exe" $bin
}

python make_icons.py icons

python -m PyInstaller --noconfirm --clean --windowed --name "Muzica pe CD" `
    --icon "icons\app.ico" `
    --add-binary "bin\*.exe;bin" `
    --add-data "icons\*.ico;icons" `
    --collect-submodules comtypes `
    --hidden-import comtypes.gen.IMAPI2 --hidden-import comtypes.gen.IMAPI2FS `
    muzica.py

Copy-Item "docs\ghid-utilizare.txt" "dist\Muzica pe CD\CITEȘTE-MĂ - Cum se folosește.txt" -Force
Write-Host "Gata: dist\Muzica pe CD"
