# clipkit setup for Windows PowerShell.
# Run from the clipkit folder:   powershell -ExecutionPolicy Bypass -File .\setup.ps1
# Checks Python, installs the Python packages transcribe.py needs, checks
# ffmpeg, then runs a 20-video search test.

$ErrorActionPreference = "Stop"

$python = $null
foreach ($candidate in @("python", "py")) {
    if (Get-Command $candidate -ErrorAction SilentlyContinue) { $python = $candidate; break }
}
if (-not $python) {
    Write-Host "Python was not found. Install Python 3.9 or newer from https://www.python.org/downloads/ and tick 'Add python.exe to PATH', then run this again." -ForegroundColor Red
    exit 1
}

$version = & $python -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ([version]$version -lt [version]"3.9") {
    Write-Host "Python $version found, but 3.9 or newer is needed." -ForegroundColor Red
    exit 1
}
Write-Host "Python $version found ($python)."

Write-Host "Installing yt-dlp and faster-whisper (used by transcribe.py)..."
& $python -m pip install --upgrade --quiet yt-dlp faster-whisper youtube-transcript-api
if ($LASTEXITCODE -ne 0) {
    Write-Host "pip install failed. clip_research.py and analyze.py still work; transcribe.py will not." -ForegroundColor Yellow
}

if (Get-Command ffmpeg -ErrorAction SilentlyContinue) {
    Write-Host "ffmpeg found."
} else {
    Write-Host "ffmpeg not found. Only needed for --frames. To install:  winget install Gyan.FFmpeg   then reopen PowerShell." -ForegroundColor Yellow
}

Write-Host "Running a 20-video search test..."
& $python clip_research.py --target 20 --out data\test_clips.csv
if ($LASTEXITCODE -ne 0) {
    Write-Host "The test failed. If the message mentions YouTube being refused, this network is blocking www.youtube.com." -ForegroundColor Red
    exit 1
}
& $python analyze.py --in data\test_clips.csv --out data\test_report.md --transcripts data\none
Remove-Item data\test_clips.csv, data\test_report.md -ErrorAction SilentlyContinue
Write-Host "Search test passed. Next:  $python transcribe.py --limit 20" -ForegroundColor Green
