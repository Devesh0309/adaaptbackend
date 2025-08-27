#!/bin/bash

echo "🚀 Starting Adaapt AI Knowledge Base System"
echo "==========================================="

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

# Start the services
echo "📦 Starting Docker services..."
docker-compose up -d

# Wait for services to be ready
echo "⏳ Waiting for services to start..."
sleep 10

# Check service status
echo "📊 Service Status:"
docker-compose ps

# Test if the API is responding
echo ""
echo "🧪 Testing API endpoints..."
echo ""

# Test basic health
echo "Testing health endpoint:"
curl -s http://localhost:8000/health | python3 -m json.tool || echo "❌ Health endpoint failed"

echo ""
echo "Testing detailed health:"
curl -s http://localhost:8000/health/detailed | python3 -m json.tool || echo "❌ Detailed health failed"

echo ""
echo "📱 API Documentation available at: http://localhost:8000/docs"
echo "🔍 Alternative docs at: http://localhost:8000/redoc" 

echo ""
echo "🎉 System is ready for testing!"
echo ""
echo "Next steps:"
echo "1. Open http://localhost:8000/docs in your browser"
echo "2. Run: python3 test_api.py"
echo "3. Test file upload via the interactive docs"

# Run the Python test script if it exists
if [ -f "test_api.py" ]; then
    echo ""
    echo "🔬 Running automated tests..."
    python3 test_api.py
fi 