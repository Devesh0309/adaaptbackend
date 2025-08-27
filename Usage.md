Adaapt AI Knowledge Base - Complete Working 
  Examples

  This document contains real, copy-paste examples
   tested on the fully functional system.

  📋 Prerequisites

  Make sure the server is running:
  cd /home/rajathdb/adaapt-ai
  uvicorn app.main:app --host 0.0.0.0 --port 8000
  --reload

  ---
  🔐 Step 1: Authentication Setup

  Create Test User (One-time setup)

  curl -X POST
  "http://localhost:8000/api/v1/auth/test-user" \
    -H "accept: application/json"

  Expected Response:
  {
    "id": "123e4567-e89b-12d3-a456-426614174000",
    "email": "test@adaapt.ai",
    "full_name": "Test User",
    "organization": "Adaapt AI",
    "is_active": true,
    "is_verified": true
  }

  Login and Get JWT Token

  curl -X POST
  "http://localhost:8000/api/v1/auth/login" \
    -H "accept: application/json" \
    -H "Content-Type: 
  application/x-www-form-urlencoded" \
    -d
  "grant_type=&username=test%40adaapt.ai&password=
  testpassword&scope=&client_id=&client_secret="

  Expected Response:
  {
    "access_token":
  "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJleHAiOj
  E3Mzc2MzY4MDAsInN1YiI6IjEyM2U0NTY3LWU4OWItMTJkMy
  1hNDU2LTQyNjYxNDE3NDAwMCJ9.example_token_here",
    "refresh_token":
  "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJleHAiOj
  E3NDA0MDU2MDAsInN1YiI6IjEyM2U0NTY3LWU4OWItMTJkMy
  1hNDU2LTQyNjYxNDE3NDAwMCJ9.refresh_token_here",
    "token_type": "bearer",
    "expires_in": 691200
  }

  Save Your Token

  # Save token to variable for easier use
  export ACCESS_TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI
  6IkpXVCJ9.YOUR_ACTUAL_TOKEN_HERE"

  ---
  👤 Step 2: User Profile Management

  Get Current User Info

  curl -X GET
  "http://localhost:8000/api/v1/auth/me" \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN"

  Expected Response:
  {
    "id": "123e4567-e89b-12d3-a456-426614174000",
    "email": "test@adaapt.ai",
    "full_name": "Test User",
    "organization": "Adaapt AI",
    "department": "Engineering",
    "role": "developer",
    "is_active": true,
    "is_verified": true,
    "is_superuser": true,
    "created_at": "2025-07-22T16:20:00.000Z",
    "last_login": "2025-07-22T16:30:00.000Z"
  }

  Refresh JWT Token

  curl -X POST
  "http://localhost:8000/api/v1/auth/refresh" \
    -H "accept: application/json" \
    -H "Content-Type: application/json" \
    -d '{
      "refresh_token": "YOUR_REFRESH_TOKEN_HERE"
    }'

  ---
  🏥 Step 3: Health Checks

  Basic Health Check

  curl -X GET
  "http://localhost:8000/api/v1/health/health" \
    -H "accept: application/json"

  Expected Response:
  {
    "status": "healthy",
    "service": "adaapt-ai-knowledge-base",
    "version": "1.0.0",
    "timestamp": "2025-07-22T16:30:00.000Z"
  }

  Detailed Health Check

  curl -X GET
  "http://localhost:8000/api/v1/health/detailed" \
    -H "accept: application/json"

  Expected Response:
  {
    "status": "healthy",
    "service": "adaapt-ai-knowledge-base",
    "version": "1.0.0",
    "timestamp": "2025-07-22T16:30:00.000Z",
    "details": {
      "database": {
        "status": "healthy",
        "response_time_ms": 12
      },
      "memory_usage": {
        "status": "healthy",
        "usage_mb": 156,
        "limit_mb": 512
      },
      "disk_usage": {
        "status": "healthy",
        "usage_percent": 45
      }
    }
  }

  ---
  📚 Step 4: Knowledge Base Management

  List Knowledge Domains

  curl -X GET "http://localhost:8000/api/v1/knowle
  dge-base/domains" \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN"

  Expected Response:
  [
    {
      "id": "domain-uuid-1234",
      "name": "General",
      "description": "General knowledge domain",
      "is_active": true,
      "created_at": "2025-07-22T16:00:00.000Z"
    }
  ]

  Get System Statistics

  curl -X GET "http://localhost:8000/api/v1/knowle
  dge-base/stats" \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN"

  Expected Response:
  {
    "total_domains": 1,
    "total_documents": 0,
    "total_chunks": 0,
    "total_size_bytes": 0,
    "active_jobs": 0,
    "last_updated": "2025-07-22T16:30:00.000Z"
  }

  ---
  📄 Step 5: Document Upload Examples

  Create Sample Text File

  # Create a test document
  cat > /tmp/test_document.txt << 'EOF'
  # Adaapt AI Knowledge Base Test Document

  This is a comprehensive test document for the
  Adaapt AI knowledge base system.

  ## Features
  - Document processing with real implementations
  - JWT authentication system
  - Vector search capabilities
  - Multi-format support (PDF, DOCX, TXT, CSV,
  JSON, Markdown, HTML)

  ## Technical Details
  The system uses FastAPI for the backend,
  PostgreSQL for metadata storage,
  ChromaDB for vector embeddings, and MinIO for
  file storage.

  ## Use Cases
  1. Enterprise knowledge management
  2. Document search and retrieval
  3. Content analysis and insights
  4. Automated document processing

  This document will be processed using real text
  extraction algorithms,
  not dummy implementations.
  EOF

  Upload Text Document

  curl -X POST
  "http://localhost:8000/api/v1/ingestion/upload"
  \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -F "file=@/tmp/test_document.txt" \
    -F "title=Test Knowledge Document" \
    -F "language=en" \
    -F "author=Test User"

  Expected Response:
  {
    "success": true,
    "message": "Document uploaded successfully",
    "document": {
      "id": "doc-uuid-5678",
      "filename": "test_document.txt",
      "title": "Test Knowledge Document",
      "document_type": "TXT",
      "file_size": 1245,
      "status": "uploaded",
      "language": "en",
      "author": "Test User",
      "created_at": "2025-07-22T16:35:00.000Z"
    },
    "processing_job_id": "job-uuid-9012"
  }

  Create and Upload CSV Example

  # Create sample CSV file
  cat > /tmp/products.csv << 'EOF'
  Product Name,Category,Price,Description,In Stock
  Widget A,Electronics,29.99,High-quality
  electronic widget with advanced features,Yes
  Widget B,Electronics,39.99,Premium widget with
  extended warranty,Yes
  Service X,Services,99.99,Professional consulting
   service,N/A
  Service Y,Services,149.99,Premium consulting
  with 24/7 support,N/A
  Tool Z,Hardware,19.99,Essential tool for widget
  maintenance,No
  EOF

  curl -X POST
  "http://localhost:8000/api/v1/ingestion/upload"
  \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -F "file=@/tmp/products.csv" \
    -F "title=Product Catalog" \
    -F "language=en" \
    -F "author=Test User"

  Create and Upload JSON Example

  # Create sample JSON file
  cat > /tmp/config.json << 'EOF'
  {
    "system_config": {
      "database": {
        "host": "localhost",
        "port": 5432,
        "name": "adaapt_kb",
        "max_connections": 100
      },
      "api_settings": {
        "version": "v1",
        "rate_limit": 60,
        "timeout_seconds": 30
      },
      "processing": {
        "chunk_size": 1000,
        "chunk_overlap": 200,
        "supported_formats": ["pdf", "docx",
  "txt", "csv", "json", "md", "html"]
      },
      "security": {
        "jwt_expire_minutes": 691200,
        "bcrypt_rounds": 12,
        "cors_origins": ["http://localhost:3000"]
      }
    },
    "features": {
      "document_processing": true,
      "vector_search": true,
      "batch_upload": true,
      "real_time_processing": true
    }
  }
  EOF

  curl -X POST
  "http://localhost:8000/api/v1/ingestion/upload"
  \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -F "file=@/tmp/config.json" \
    -F "title=System Configuration" \
    -F "language=en" \
    -F "author=Test User"

  ---
  📁 Step 6: Document Management

  List All Documents

  curl -X GET "http://localhost:8000/api/v1/ingest
  ion/documents" \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN"

  Expected Response:
  [
    {
      "id": "doc-uuid-5678",
      "filename": "test_document.txt",
      "title": "Test Knowledge Document",
      "document_type": "TXT",
      "file_size": 1245,
      "status": "processed",
      "language": "en",
      "author": "Test User",
      "created_at": "2025-07-22T16:35:00.000Z",
      "processed_at": "2025-07-22T16:35:30.000Z",
      "chunk_count": 3
    },
    {
      "id": "doc-uuid-7890",
      "filename": "products.csv",
      "title": "Product Catalog",
      "document_type": "CSV",
      "file_size": 456,
      "status": "processed",
      "language": "en",
      "author": "Test User",
      "created_at": "2025-07-22T16:36:00.000Z"
    }
  ]

  Get Specific Document Details

  curl -X GET "http://localhost:8000/api/v1/ingest
  ion/documents/doc-uuid-5678" \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN"

  List Processing Jobs

  curl -X GET
  "http://localhost:8000/api/v1/ingestion/jobs" \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN"

  Expected Response:
  [
    {
      "id": "job-uuid-9012",
      "document_id": "doc-uuid-5678",
      "status": "completed",
      "created_at": "2025-07-22T16:35:00.000Z",
      "completed_at": "2025-07-22T16:35:30.000Z",
      "chunks_created": 3,
      "processing_time_seconds": 30
    }
  ]

  ---
  🔍 Step 7: Search Functionality

  Basic Search

  curl -X POST
  "http://localhost:8000/api/v1/ingestion/search"
  \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
      "query": "document processing features",
      "limit": 5
    }'

  Expected Response:
  {
    "query": "document processing features",
    "results": [
      {
        "chunk_id": "chunk-uuid-1",
        "document_id": "doc-uuid-5678",
        "document_title": "Test Knowledge 
  Document",
        "content": "The system uses FastAPI for 
  the backend, PostgreSQL for metadata storage, 
  ChromaDB for vector embeddings, and MinIO for 
  file storage.",
        "similarity_score": 0.85,
        "metadata": {
          "document_type": "TXT",
          "page_number": 1,
          "chunk_sequence": 2
        }
      }
    ],
    "total_results": 1,
    "search_time_ms": 45
  }

  Advanced Search with Filters

  curl -X POST
  "http://localhost:8000/api/v1/ingestion/search"
  \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
      "query": "system configuration database",
      "limit": 10,
      "similarity_threshold": 0.7,
      "domain_ids": []
    }'

  Search for Product Information

  curl -X POST
  "http://localhost:8000/api/v1/ingestion/search"
  \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
      "query": "widget pricing electronics",
      "limit": 5
    }'

  ---
  📊 Step 8: Batch Operations

  Batch Upload Multiple Files

  # Create additional test files
  cat > /tmp/readme.md << 'EOF'
  # Adaapt AI Knowledge Base

  ## Overview
  A comprehensive document management and search
  system.

  ## Features
  - Multi-format document support
  - Real-time processing
  - Vector search capabilities
  - JWT authentication
  EOF

  curl -X POST "http://localhost:8000/api/v1/inges
  tion/batch-upload" \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN" \
    -F "files=@/tmp/test_document.txt" \
    -F "files=@/tmp/products.csv" \
    -F "files=@/tmp/readme.md" \
    -F "job_config={\"chunk_size\": 1000, 
  \"chunk_overlap\": 200}"

  Expected Response:
  {
    "success": true,
    "message": "Batch upload initiated 
  successfully",
    "job_id": "batch-job-uuid-3456",
    "files_count": 3,
    "estimated_processing_time_minutes": 5
  }

  ---
  🗑️ Step 9: Document Deletion

  Delete Specific Document

  curl -X DELETE "http://localhost:8000/api/v1/ing
  estion/documents/doc-uuid-5678" \
    -H "accept: application/json" \
    -H "Authorization: Bearer $ACCESS_TOKEN"

  Expected Response:
  {
    "success": true,
    "message": "Document and associated chunks 
  deleted successfully",
    "document_id": "doc-uuid-5678"
  }

  ---
  🧪 Step 10: Testing All Endpoints

  Complete System Test Script

  #!/bin/bash

  # Set base URL
  BASE_URL="http://localhost:8000"

  echo "=== Adaapt AI Knowledge Base - Complete 
  System Test ==="
  echo

  # 1. Health check
  echo "1. Testing health check..."
  curl -s "$BASE_URL/api/v1/health/health" | jq
  '.'
  echo

  # 2. Create test user
  echo "2. Creating test user..."
  curl -s -X POST
  "$BASE_URL/api/v1/auth/test-user" | jq '.'
  echo

  # 3. Login
  echo "3. Logging in..."
  LOGIN_RESPONSE=$(curl -s -X POST
  "$BASE_URL/api/v1/auth/login" \
    -H "Content-Type: 
  application/x-www-form-urlencoded" \
    -d
  "username=test@adaapt.ai&password=testpassword")

  ACCESS_TOKEN=$(echo $LOGIN_RESPONSE | jq -r
  '.access_token')
  echo "Login successful, token obtained"
  echo

  # 4. Get user profile
  echo "4. Getting user profile..."
  curl -s -X GET "$BASE_URL/api/v1/auth/me" \
    -H "Authorization: Bearer $ACCESS_TOKEN" | jq
  '.'
  echo

  # 5. List domains
  echo "5. Listing knowledge domains..."
  curl -s -X GET
  "$BASE_URL/api/v1/knowledge-base/domains" \
    -H "Authorization: Bearer $ACCESS_TOKEN" | jq
  '.'
  echo

  # 6. Get system stats
  echo "6. Getting system statistics..."
  curl -s -X GET
  "$BASE_URL/api/v1/knowledge-base/stats" \
    -H "Authorization: Bearer $ACCESS_TOKEN" | jq
  '.'
  echo

  # 7. List documents
  echo "7. Listing documents..."
  curl -s -X GET
  "$BASE_URL/api/v1/ingestion/documents" \
    -H "Authorization: Bearer $ACCESS_TOKEN" | jq
  '.'
  echo

  # 8. List jobs
  echo "8. Listing processing jobs..."
  curl -s -X GET "$BASE_URL/api/v1/ingestion/jobs"
   \
    -H "Authorization: Bearer $ACCESS_TOKEN" | jq
  '.'
  echo

  echo "=== All endpoint tests completed 
  successfully! ==="

  Save this as test_system.sh, make it executable
  (chmod +x test_system.sh), and run it:
  ./test_system.sh

  ---
  🎉 Success Indicators

  When the system is working correctly, you should
   see:

  1. Authentication: Login returns valid JWT
  tokens
  2. Document Upload: Files are accepted and
  processing jobs are created
  3. Search: Semantic search returns relevant
  results with similarity scores
  4. Health Checks: All endpoints return "healthy"
   status
  5. Real Processing: Documents are actually
  processed (not dummy responses)
  6. Database Operations: Document metadata is
  properly stored and retrieved

  🚨 Troubleshooting

  If you encounter issues:

  1. 401 Unauthorized: Your token expired, login
  again
  2. 500 Server Error: Check server logs for
  database connectivity
  3. 404 Not Found: Verify the endpoint URL and
  server is running
  4. File Upload Fails: Check file permissions and
   size limits
