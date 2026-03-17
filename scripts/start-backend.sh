#!/bin/bash
set -euo pipefail

WORKSPACE="C:/Users/robin/workspace/gemini-workspace"
cd "$WORKSPACE"

# Create venv if not exists
if [ ! -d "adk-backend/.venv" ]; then
    echo "Creating Python virtual environment..."
    uv venv "adk-backend/.venv"
fi

# Install dependencies
source "adk-backend/.venv/Scripts/activate" 2>/dev/null || source "adk-backend/.venv/bin/activate"
uv pip install -e "adk-backend[dev]"

# Ensure data directory exists
mkdir -p data

# Start the server
echo "Starting ADK backend on http://127.0.0.1:8000..."
cd adk-backend
uvicorn server:app --host 127.0.0.1 --port 8000 --reload
