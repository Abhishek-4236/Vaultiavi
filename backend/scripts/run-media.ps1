$ErrorActionPreference = 'Stop'
$backend = Split-Path -Parent $PSScriptRoot
$ffprobe = Get-ChildItem (Join-Path $backend '.tools\ffmpeg\unpacked') -Recurse -Filter ffprobe.exe | Select-Object -First 1
if (-not $ffprobe) { throw 'FFmpeg tools were not found in backend/.tools.' }
$env:PATH = "$($ffprobe.DirectoryName);$env:PATH"
$env:WHISPER_MODEL_SIZE = Join-Path $backend '.tools\models\whisper-small'
if (Test-Path 'C:\Program Files\Tesseract-OCR\tesseract.exe') {
    $env:TESSERACT_BIN = 'C:\Program Files\Tesseract-OCR\tesseract.exe'
}
Set-Location $backend
& (Join-Path $backend '.venv312\Scripts\python.exe') -m uvicorn app.main:app --host 127.0.0.1 --port 8000
