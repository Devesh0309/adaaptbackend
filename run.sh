#!/bin/bash

echo "🚀 Starting Adaapt AI Knowledge Base System"
echo "============================================"

# Check if uvicorn is installed
if ! command -v uvicorn &> /dev/null; then
    echo "❌ uvicorn not found. Installing..."
    pip install uvicorn[standard]
fi

# Set the project root as the current directory
export PYTHONPATH="$(pwd):$PYTHONPATH"

echo "📍 Project root: $(pwd)"
echo "🐍 Python path: $PYTHONPATH"
echo "📝 API Documentation will be available at: http://localhost:8000/docs"
echo "🔧 Interactive API at: http://localhost:8000/redoc"
echo "❤️  Health Check at: http://localhost:8000/health"
echo ""

# Run with uvicorn
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload 