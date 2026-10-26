# OddLambda Content Engine - one-time setup for Windows (run via Setup.bat)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Have($c) { [bool](Get-Command $c -ErrorAction SilentlyContinue) }
function Step($t) { Write-Host ""; Write-Host "== $t" -ForegroundColor Cyan }
$restart = $false

Step "Python"
$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPy) {
    Write-Host "Using the existing .venv"
} else {
    if (Have "py") { & py -3.12 -m venv .venv; if ($LASTEXITCODE -ne 0) { & py -3 -m venv .venv } }
    elseif (Have "python") { & python -m venv .venv }
    else {
        Write-Host "Python is not installed. Get Python 3.12 from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run Setup.bat again." -ForegroundColor Red
        exit 1
    }
}
& $venvPy -c "import sys; assert sys.version_info >= (3, 10), sys.version; print('Python', sys.version.split()[0])"
if ($LASTEXITCODE -ne 0) { Write-Host "Python 3.10 or newer is needed (3.12 recommended)." -ForegroundColor Red; exit 1 }

Step "Python packages"
& $venvPy -m pip install --upgrade pip --quiet
& $venvPy -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { Write-Host "pip install failed (see above)." -ForegroundColor Red; exit 1 }

Step "Chromium for rendering"
& $venvPy -m playwright install chromium
if ($LASTEXITCODE -ne 0) { Write-Host "Chromium install failed (see above)." -ForegroundColor Red; exit 1 }

Step "ffmpeg"
if (Have "ffmpeg") { Write-Host "ffmpeg found" }
elseif (Have "winget") {
    winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
    $restart = $true
} else { Write-Host "Install ffmpeg: https://www.gyan.dev/ffmpeg/builds/ and add its bin folder to PATH." -ForegroundColor Yellow; $restart = $true }

Step "Node.js (for hosting / Instagram)"
if (Have "node") { Write-Host ("Node " + (node -v)) }
elseif (Have "winget") {
    winget install --id OpenJS.NodeJS.LTS -e --accept-source-agreements --accept-package-agreements
    $restart = $true
} else { Write-Host "Install Node.js LTS from https://nodejs.org" -ForegroundColor Yellow; $restart = $true }

Step "Settings file"
if (-not (Test-Path ".env")) { "# OddLambda Studio settings. Keep this file private; it is not committed." | Out-File -Encoding utf8 ".env"; Write-Host "Created .env (fill it in from Studio > Settings)" }
else { Write-Host ".env exists" }
if ((Test-Path ".gitignore") -and -not (Select-String -Path ".gitignore" -Pattern '^\.env$' -Quiet)) { Add-Content ".gitignore" "`n.env" }

Write-Host ""
if ($restart) {
    Write-Host "Installed new programs. Close this window and run Setup.bat ONE more time to finish." -ForegroundColor Yellow
} else {
    Write-Host "Setup complete. Double-click 'Start Studio.bat' to open OddLambda Studio." -ForegroundColor Green
}
