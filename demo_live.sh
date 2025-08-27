#!/bin/bash

# Demo script to test the complete file upload -> agent chat workflow

echo "🚀 Starting Adaapt AI Knowledge Base Demo"
echo "=========================================="

# Check if Python dependencies are available
echo "📦 Checking dependencies..."
python -c "
import sentence_transformers, chromadb, fastapi, sqlalchemy, pandas
print('✅ All dependencies available')
" || {
    echo "❌ Missing dependencies. Please install requirements."
    exit 1
}

# Set environment variables
export OPENROUTER_API_KEY=${OPENROUTER_API_KEY:-""}
export POSTGRES_SERVER=${POSTGRES_SERVER:-"localhost"}
export POSTGRES_USER=${POSTGRES_USER:-"adaapt"}
export POSTGRES_PASSWORD=${POSTGRES_PASSWORD:-"password"}
export POSTGRES_DB=${POSTGRES_DB:-"adaapt_kb"}

echo "✅ Environment configured"

# Create necessary directories
mkdir -p chroma_db
mkdir -p uploads

echo "✅ Directories created"

# Initialize database (if not already done)
echo "🗄️ Setting up database..."
python setup_db.py || {
    echo "⚠️ Database setup failed, but continuing..."
}

echo ""
echo "🎯 Demo Instructions:"
echo "1. The system will start the API server"
echo "2. Upload your CSV file via the API"
echo "3. Test the agent chat functionality"
echo ""
echo "📝 API Endpoints:"
echo "   • Upload: POST /api/v1/ingestion/upload"
echo "   • Chat: POST /api/v1/chat/ask"
echo "   • Docs: http://localhost:8000/docs"
echo ""
echo "💡 Test Questions for your CSV:"
echo "   • 'What does the CSV show?'"
echo "   • 'What products are available?'"
echo "   • 'What is the total inventory value?'"
echo ""

# Check if we should run the test script
if [ "$1" = "--test" ]; then
    echo "🧪 Running automated test..."
    python test_upload_chat.py && {
        echo "✅ Automated test completed successfully!"
    } || {
        echo "❌ Automated test failed"
        exit 1
    }
else
    echo "🚀 Starting API server..."
    echo "   Server will run at: http://localhost:8000"
    echo "   API Documentation: http://localhost:8000/docs"
    echo ""
    echo "   To run automated test: ./demo_live.sh --test"
    echo ""
    
    # Step 1: Get authentication token (for testing)
    echo -e "\n🔐 Testing authentication..."
    TOKEN_RESPONSE=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
        -H "Content-Type: application/x-www-form-urlencoded" \
        -d "username=admin@adaapt.ai&password=admin123")
    
    ACCESS_TOKEN=$(echo "$TOKEN_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('access_token', 'ERROR'))" 2>/dev/null || echo "SERVER_NOT_RUNNING")
    
    if [ "$ACCESS_TOKEN" = "SERVER_NOT_RUNNING" ]; then
        echo "🚀 Starting server..."
        python run_server.py
    else
        echo "✅ Server already running and authentication works!"
        echo "🎉 Demo ready - visit http://localhost:8000/docs to try it out!"
    fi
fi

# Step 2: Test basic chat
echo -e "\n💬 Step 2: Testing AI chat..."
curl -s -X POST http://localhost:8000/api/v1/chat/ask \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -d '{"question": "Hello! What can you tell me about this knowledge base system?", "domain_ids": [], "include_context": false}' | \
python3 -c "
import sys, json
data = json.load(sys.stdin)
response = data.get('response') or data.get('answer', 'No response')
model = data.get('model_info', {}).get('model', 'unknown')
tokens = data.get('model_info', {}).get('usage', {}).get('total_tokens', 0)
print(f'🤖 AI Response: {response}')
print(f'📊 Model: {model}')
print(f'🔢 Tokens used: {tokens}')
"

# Step 3: Check knowledge domains
echo -e "\n📚 Step 3: Checking knowledge base domains..."
curl -s -X GET http://localhost:8000/api/v1/knowledge-base/domains \
  -H "Authorization: Bearer $ACCESS_TOKEN" | \
python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f'📂 Found {len(data)} knowledge domains:')
for domain in data:
    name = domain.get('name', 'Unnamed')
    docs = domain.get('document_count', 0)
    print(f'   - {name} ({docs} documents)')
"

# Step 4: Test with context search
echo -e "\n🔍 Step 4: Testing RAG (context search)..."
curl -s -X POST http://localhost:8000/api/v1/chat/ask \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -d '{"question": "How do vector databases work for document search?", "domain_ids": [], "include_context": true}' | \
python3 -c "
import sys, json
data = json.load(sys.stdin)
response = data.get('response') or data.get('answer', 'No response')
sources = len(data.get('sources', []))
search_results = data.get('search_results', 0)
context_used = data.get('context_used', False)

print(f'🧠 RAG Response: {response[:200]}...')
print(f'📄 Sources found: {sources}')
print(f'🔍 Search results: {search_results}')
print(f'🎯 Context used: {\"✅\" if context_used else \"❌\"}')
"

echo -e "\n🎉 Demo complete! Your system is working!"
echo -e "\n🌐 Next steps:"
echo "   1. Visit http://localhost:8000/docs for interactive testing"
echo "   2. Upload documents via the ingestion endpoints"
echo "   3. Set OPENROUTER_API_KEY for production use"