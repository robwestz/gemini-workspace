# Start the ADK Python backend
$ErrorActionPreference = "Stop"

$workspace = "C:\Users\robin\workspace\gemini-workspace"
Set-Location $workspace

# Create venv if not exists
if (-not (Test-Path "$workspace\adk-backend\.venv")) {
    Write-Host "Creating Python virtual environment..."
    uv venv "$workspace\adk-backend\.venv"
}

# Activate and install
& "$workspace\adk-backend\.venv\Scripts\Activate.ps1"
uv pip install -e "$workspace\adk-backend[dev]"

# Ensure data directory exists
New-Item -ItemType Directory -Force -Path "$workspace\data" | Out-Null

# Start the server
Write-Host "Starting ADK backend on http://127.0.0.1:8000..."
Set-Location "$workspace\adk-backend"
uvicorn server:app --host 127.0.0.1 --port 8000 --reload
