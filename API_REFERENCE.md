# 📚 Adaapt AI Knowledge Base - API Reference

## 🔐 Authentication

### Login
```http
POST /api/v1/auth/login
Content-Type: application/x-www-form-urlencoded

username=admin@adaapt.ai&password=admin123
```

**Response:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 691200
}
```

### Headers for Authenticated Requests
```http
Authorization: Bearer YOUR_ACCESS_TOKEN
```

## 📂 Knowledge Base Management

### List Domains
```http
GET /api/v1/knowledge-base/domains
Authorization: Bearer YOUR_ACCESS_TOKEN
```

**Response:**
```json
[
  {
    "id": "79c467c6-ad75-4fb0-a061-d0fd575da963",
    "name": "sales",
    "display_name": "Sales",
    "description": "Knowledge domain for sales information",
    "is_active": true,
    "chunk_size": 1000,
    "chunk_overlap": 200,
    "created_at": "2025-07-22T19:28:47.085508Z",
    "updated_at": "2025-07-22T19:28:47.085509Z"
  }
]
```

### Get Domain Statistics
```http
GET /api/v1/knowledge-base/domains/{domain_id}/stats
Authorization: Bearer YOUR_ACCESS_TOKEN
```

**Response:**
```json
{
  "domain_id": "79c467c6-ad75-4fb0-a061-d0fd575da963",
  "domain_name": "sales",
  "total_documents": 5,
  "total_chunks": 10,
  "total_size_bytes": 15420,
  "active_documents": 5,
  "failed_documents": 0,
  "last_ingestion": "2025-07-23T04:52:46.609439Z"
}
```

## 📤 Document Ingestion

### Upload Single Document
```http
POST /api/v1/ingestion/upload
Authorization: Bearer YOUR_ACCESS_TOKEN
Content-Type: multipart/form-data

domain_id: 79c467c6-ad75-4fb0-a061-d0fd575da963
title: My CSV Data
author: Data Team
file: [binary file data]
```

**Supported File Types:**
- CSV (`.csv`)
- PDF (`.pdf`)
- DOCX (`.docx`)
- TXT (`.txt`)
- JSON (`.json`)
- HTML (`.html`)
- Markdown (`.md`)

**Response:**
```json
{
  "document_id": "b0c80d34-8202-4f75-8962-2ea2ff223f8c",
  "filename": "my_data.csv",
  "file_size": 1069,
  "status": "uploaded",
  "message": "Document uploaded successfully and queued for processing"
}
```

### List Documents
```http
GET /api/v1/ingestion/documents?limit=10&offset=0
Authorization: Bearer YOUR_ACCESS_TOKEN
```

**Query Parameters:**
- `domain_id` (optional): Filter by specific domain
- `status` (optional): Filter by processing status (`pending`, `processing`, `completed`, `failed`)
- `limit` (default: 50): Number of documents to return
- `offset` (default: 0): Number of documents to skip

**Response:**
```json
[
  {
    "id": "b0c80d34-8202-4f75-8962-2ea2ff223f8c",
    "filename": "f4916819-c1eb-4609-b5cd-65dfb1e9e449.txt",
    "title": "Test Document Upload",
    "document_type": "txt",
    "status": "completed",
    "file_size": 1069,
    "chunk_count": 2,
    "created_at": "2025-07-23T04:52:46.609439Z",
    "domain_id": "79c467c6-ad75-4fb0-a061-d0fd575da963"
  }
]
```

### Get Document Details
```http
GET /api/v1/ingestion/documents/{document_id}
Authorization: Bearer YOUR_ACCESS_TOKEN
```

### Delete Document
```http
DELETE /api/v1/ingestion/documents/{document_id}
Authorization: Bearer YOUR_ACCESS_TOKEN
```

## 🔍 Search & Retrieval

### Semantic Search
```http
POST /api/v1/ingestion/search
Authorization: Bearer YOUR_ACCESS_TOKEN
Content-Type: application/json

{
  "query": "financial projections",
  "domain_ids": ["79c467c6-ad75-4fb0-a061-d0fd575da963"],
  "limit": 10,
  "similarity_threshold": 0.3,
  "include_metadata": true
}
```

**Parameters:**
- `query` (required): Search query text
- `domain_ids` (optional): Specific domains to search in
- `limit` (default: 10): Maximum results to return
- `similarity_threshold` (default: 0.7): Minimum similarity score
- `include_metadata` (default: false): Include document metadata

**Response:**
```json
{
  "query": "financial projections",
  "results": [
    {
      "chunk_id": "18e789f5-84f7-4f5d-aa9e-e166c603a896",
      "document_id": "b0c80d34-8202-4f75-8962-2ea2ff223f8c",
      "domain_id": "79c467c6-ad75-4fb0-a061-d0fd575da963",
      "content": "Vector databases are specialized storage systems...",
      "similarity_score": 0.8,
      "document_filename": "test_document.txt",
      "document_title": "Test Document Upload",
      "page_number": null,
      "section_title": null,
      "metadata": null
    }
  ],
  "total_results": 1,
  "search_time_ms": 137.48
}
```

## 🤖 AI Chat Interface

### Ask Question with Context (RAG)
```http
POST /api/v1/chat/ask
Authorization: Bearer YOUR_ACCESS_TOKEN
Content-Type: application/json

{
  "question": "What does the CSV show?",
  "domain_ids": ["79c467c6-ad75-4fb0-a061-d0fd575da963"],
  "limit": 5
}
```

**Parameters:**
- `question` (required): Question to ask
- `domain_ids` (optional): Domains to search for context
- `limit` (default: 5): Maximum context chunks to retrieve

**Response:**
```json
{
  "question": "What does the CSV show?",
  "answer": "Based on the uploaded CSV data, it contains product information including names, categories, prices, stock levels, and descriptions. The data shows 5 products ranging from electronics to accessories with prices from $29.99 to $999.99.",
  "context_used": true,
  "sources": [
    {
      "document_id": "7abaa475-047a-4337-9002-afdd2d29e8fa",
      "document_title": "Product Data CSV",
      "similarity_score": 0.85,
      "domain_id": "79c467c6-ad75-4fb0-a061-d0fd575da963"
    }
  ],
  "search_results": 3,
  "model_info": {
    "model": "google/gemma-2-9b-it:free",
    "usage": {
      "prompt_tokens": 472,
      "completion_tokens": 142,
      "total_tokens": 614
    }
  }
}
```

### Conversational Chat
```http
POST /api/v1/chat/chat
Authorization: Bearer YOUR_ACCESS_TOKEN
Content-Type: application/json

{
  "messages": [
    {"role": "user", "content": "Hello, what can you tell me about the uploaded documents?"},
    {"role": "assistant", "content": "I can help you with information from your knowledge base..."},
    {"role": "user", "content": "What products do we have in stock?"}
  ],
  "domain_ids": ["79c467c6-ad75-4fb0-a061-d0fd575da963"],
  "include_context": true
}
```

**Response:**
```json
{
  "response": "Based on your uploaded inventory data, you have several products in stock including laptops (50 units), wireless mice (200 units), mechanical keyboards (150 units), 4K monitors (75 units), and noise-cancelling headphones (100 units).",
  "context_included": true,
  "model_info": {
    "model": "google/gemma-2-9b-it:free",
    "usage": {
      "prompt_tokens": 324,
      "completion_tokens": 87,
      "total_tokens": 411
    }
  }
}
```

## 📊 Analytics & Monitoring

### Vector Database Statistics
```http
GET /api/v1/chat/embeddings/stats
Authorization: Bearer YOUR_ACCESS_TOKEN
```

**Response:**
```json
{
  "total_domains": 8,
  "domain_stats": [
    {
      "domain_id": "79c467c6-ad75-4fb0-a061-d0fd575da963",
      "chunk_count": 10,
      "collection_name": "domain_79c467c6-ad75-4fb0-a061-d0fd575da963"
    }
  ],
  "total_chunks": 10
}
```

### System Statistics
```http
GET /api/v1/knowledge-base/stats
Authorization: Bearer YOUR_ACCESS_TOKEN
```

### Health Checks
```http
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "service": "adaapt-ai-knowledge-base",
  "version": "1.0.0",
  "environment": "development",
  "timestamp": 1753246333.67
}
```

```http
GET /health/detailed
```

**Response:**
```json
{
  "status": "healthy",
  "service": "adaapt-ai-knowledge-base",
  "version": "1.0.0",
  "environment": "development",
  "timestamp": 1753246333.67,
  "checks": {
    "database": "healthy",
    "api": "healthy"
  }
}
```

## 🔄 Batch Operations

### Batch Upload
```http
POST /api/v1/ingestion/batch-upload
Authorization: Bearer YOUR_ACCESS_TOKEN
Content-Type: multipart/form-data

domain_id: 79c467c6-ad75-4fb0-a061-d0fd575da963
job_name: Q4 Report Upload
chunk_size: 1000
chunk_overlap: 200
files: [multiple file data]
```

**Response:**
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "job_name": "Q4 Report Upload",
  "total_files": 5,
  "status": "queued",
  "message": "Batch ingestion job created and queued for processing"
}
```

### List Ingestion Jobs
```http
GET /api/v1/ingestion/jobs
Authorization: Bearer YOUR_ACCESS_TOKEN
```

### Get Job Status
```http
GET /api/v1/ingestion/jobs/{job_id}
Authorization: Bearer YOUR_ACCESS_TOKEN
```

## 🎯 Usage Patterns

### Typical Workflow
1. **Login** → Get access token
2. **List Domains** → Find target domain ID
3. **Upload Document** → Get document ID
4. **Wait for Processing** → Check document status
5. **Ask Questions** → Use chat endpoint with context
6. **Search Directly** → Use search endpoint for specific queries

### Best Practices
- Always check `context_used: true` to ensure AI is using your documents
- Use specific domain IDs for faster searches
- Monitor `search_results` count to verify content is being found
- Check `chunk_count` after upload to ensure proper processing

### Error Handling
- `401 Unauthorized` → Token expired, re-authenticate
- `403 Forbidden` → Insufficient permissions for domain
- `404 Not Found` → Document or domain doesn't exist
- `413 Request Entity Too Large` → File exceeds size limit
- `422 Unprocessable Entity` → Invalid file type or parameters

## 🔧 Configuration Parameters

### Environment Variables
```bash
# AI Model Configuration
EMBEDDING_MODEL="sentence-transformers/all-MiniLM-L6-v2"
OPENROUTER_API_KEY="your_api_key"

# Processing Configuration
DEFAULT_CHUNK_SIZE=1000
DEFAULT_CHUNK_OVERLAP=200
MAX_FILE_SIZE_MB=100

# Database Configuration
POSTGRES_SERVER="localhost"
POSTGRES_USER="adaapt"
POSTGRES_PASSWORD="password"
POSTGRES_DB="adaapt_kb"

# Vector Database
CHROMA_PERSIST_DIRECTORY="./chroma_db"
```

### Supported MIME Types
```python
SUPPORTED_FILE_TYPES = [
    "text/plain",
    "application/pdf", 
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/csv",
    "application/json",
    "text/markdown",
    "text/html"
]
```

This API reference covers all functional endpoints in the production-ready system.