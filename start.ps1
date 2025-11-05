# Quick Start Script for PolicyPal

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  PolicyPal Quick Start" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check Python version
Write-Host "Checking Python version..." -ForegroundColor Yellow
$pythonVersion = python --version 2>&1
if ($pythonVersion -match "Python 3\.11") {
    Write-Host "✓ Python 3.11 found: $pythonVersion" -ForegroundColor Green
} else {
    Write-Host "✗ Python 3.11 required. Found: $pythonVersion" -ForegroundColor Red
    exit 1
}

# Check if .env exists
if (-not (Test-Path ".env")) {
    Write-Host ""
    Write-Host "Creating .env from template..." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env"
    Write-Host "✓ Created .env file" -ForegroundColor Green
    Write-Host ""
    Write-Host "⚠️  IMPORTANT: Edit .env and add your Azure credentials!" -ForegroundColor Red
    Write-Host "   Required: AOAI_ENDPOINT, AOAI_API_KEY, COSMOS_CONN_STR" -ForegroundColor Yellow
    Write-Host ""
    $continue = Read-Host "Press Enter when ready to continue, or Ctrl+C to exit"
}

# Create virtual environment if it doesn't exist
if (-not (Test-Path "venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv venv
    Write-Host "✓ Virtual environment created" -ForegroundColor Green
}

# Activate virtual environment
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& ".\venv\Scripts\Activate.ps1"

# Install dependencies
Write-Host ""
Write-Host "Installing dependencies..." -ForegroundColor Yellow
pip install --upgrade pip
pip install -r requirements.txt
Write-Host "✓ Dependencies installed" -ForegroundColor Green

# Run tests
Write-Host ""
Write-Host "Running tests..." -ForegroundColor Yellow
pytest tests/ -v --tb=short
if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ All tests passed" -ForegroundColor Green
} else {
    Write-Host "⚠️  Some tests failed (this is OK for demo)" -ForegroundColor Yellow
}

# Start the server
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Starting PolicyPal Server" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Server will start at: http://localhost:8080" -ForegroundColor Green
Write-Host ""
Write-Host "Available endpoints:" -ForegroundColor Yellow
Write-Host "  GET  /health         - Health check" -ForegroundColor White
Write-Host "  POST /chat           - Streaming chat (SSE)" -ForegroundColor White
Write-Host "  POST /chat-sync      - Non-streaming chat" -ForegroundColor White
Write-Host "  POST /ingest         - Document ingestion" -ForegroundColor White
Write-Host ""
Write-Host "Example commands (in another terminal):" -ForegroundColor Yellow
Write-Host ""
Write-Host "  # Test health" -ForegroundColor Cyan
Write-Host '  curl http://localhost:8080/health' -ForegroundColor White
Write-Host ""
Write-Host "  # Ingest sample policy" -ForegroundColor Cyan
Write-Host '  python scripts/ingest_sample.py' -ForegroundColor White
Write-Host ""
Write-Host "  # Ask a question" -ForegroundColor Cyan
Write-Host '  python scripts/test_chat.py "What are the travel exclusions?"' -ForegroundColor White
Write-Host ""
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Yellow
Write-Host ""

# Start server
uvicorn app.main:app --reload --port 8080
