#!/bin/bash

echo "========================================"
echo "  PolicyPal Quick Start"
echo "========================================"
echo ""

# Check Python version
echo "Checking Python version..."
PYTHON_VERSION=$(python3 --version 2>&1)
if [[ $PYTHON_VERSION == *"3.11"* ]]; then
    echo "✓ Python 3.11 found: $PYTHON_VERSION"
else
    echo "✗ Python 3.11 required. Found: $PYTHON_VERSION"
    exit 1
fi

# Check if .env exists
if [ ! -f ".env" ]; then
    echo ""
    echo "Creating .env from template..."
    cp .env.example .env
    echo "✓ Created .env file"
    echo ""
    echo "⚠️  IMPORTANT: Edit .env and add your Azure credentials!"
    echo "   Required: AOAI_ENDPOINT, AOAI_API_KEY, COSMOS_CONN_STR"
    echo ""
    read -p "Press Enter when ready to continue, or Ctrl+C to exit"
fi

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "✓ Virtual environment created"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt
echo "✓ Dependencies installed"

# Run tests
echo ""
echo "Running tests..."
pytest tests/ -v --tb=short
if [ $? -eq 0 ]; then
    echo "✓ All tests passed"
else
    echo "⚠️  Some tests failed (this is OK for demo)"
fi

# Start the server
echo ""
echo "========================================"
echo "  Starting PolicyPal Server"
echo "========================================"
echo ""
echo "Server will start at: http://localhost:8080"
echo ""
echo "Available endpoints:"
echo "  GET  /health         - Health check"
echo "  POST /chat           - Streaming chat (SSE)"
echo "  POST /chat-sync      - Non-streaming chat"
echo "  POST /ingest         - Document ingestion"
echo ""
echo "Example commands (in another terminal):"
echo ""
echo "  # Test health"
echo '  curl http://localhost:8080/health'
echo ""
echo "  # Ingest sample policy"
echo '  python scripts/ingest_sample.py'
echo ""
echo "  # Ask a question"
echo '  python scripts/test_chat.py "What are the travel exclusions?"'
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

# Start server
uvicorn app.main:app --reload --port 8080
