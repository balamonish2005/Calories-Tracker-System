# Run helper for Calory Calculate (PowerShell)
# Usage: Open PowerShell in project root and run: ./run.ps1

Param(
    [switch]$InstallOnly
)

Write-Host "Starting run helper..." -ForegroundColor Cyan

# Create venv if missing
if (-not (Test-Path -Path .venv)) {
    Write-Host "Creating virtual environment .venv..." -ForegroundColor Yellow
    python -m venv .venv
} else {
    Write-Host "Virtual environment .venv already exists." -ForegroundColor Green
}

# Activate venv (use PowerShell activation)
$activate = Join-Path -Path (Get-Location) -ChildPath ".venv\Scripts\Activate.ps1"
if (Test-Path $activate) {
    Write-Host "Activating virtual environment..." -ForegroundColor Green
    & $activate
} else {
    Write-Host "Activation script not found: $activate" -ForegroundColor Red
}

# Ensure pip is available and upgrade
Write-Host "Upgrading pip..." -ForegroundColor Yellow
python -m pip install --upgrade pip

# Install requirements
if (Test-Path 'requirements.txt') {
    Write-Host "Installing requirements from requirements.txt..." -ForegroundColor Yellow
    pip install -r requirements.txt
} else {
    Write-Host "requirements.txt not found, installing Flask and Pillow by default..." -ForegroundColor Yellow
    pip install Flask Pillow
}

if ($InstallOnly) {
    Write-Host "Install complete. Exiting as requested by -InstallOnly flag." -ForegroundColor Green
    exit 0
}

# Optionally set SECRET_KEY for development
if (-not $env:SECRET_KEY) {
    $env:SECRET_KEY = 'dev-secret'
    Write-Host "Using default SECRET_KEY for local dev (dev-secret)." -ForegroundColor Yellow
}

# Run the Flask app
Write-Host "Starting Flask app (python app.py). Press Ctrl+C to stop." -ForegroundColor Cyan
python app.py
