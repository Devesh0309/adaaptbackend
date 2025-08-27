# 🔧 Troubleshooting Guide - Adaapt AI Knowledge Base

## 🚨 Common Issues & Solutions

### 1. "Context Used: False" - Agent Not Using Uploaded Documents

**Symptoms:**
```json
{
  "context_used": false,
  "search_results": 0,
  "sources": []
}
```

**Root Causes & Solutions:**

#### A. Document Not Processed Yet
**Check:** Document processing status
```bash
curl -X GET "http://localhost:8000/api/v1/ingestion/documents/{document_id}" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**Solution:** Wait for `"status": "completed"` before asking questions.

#### B. Vector Database Empty
**Check:** Embedding statistics
```bash
curl -X GET "http://localhost:8000/api/v1/chat/embeddings/stats" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**Solution:** If `"total_chunks": 0`, re-upload and process documents.

#### C. Similarity Threshold Too High
**Check:** Try direct search with low threshold
```bash
curl -X POST "http://localhost:8000/api/v1/ingestion/search" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "your query",
    "domain_ids": ["YOUR_DOMAIN_ID"],
    "similarity_threshold": 0.1
  }'
```

**Solution:** If this returns results, the threshold in chat is too restrictive.

### 2. File Upload Failures

**Symptoms:**
- 413 Request Entity Too Large
- 400 Bad Request - Unsupported file type
- 500 Internal Server Error during upload

**Solutions:**

#### A. File Size Issues
```bash
# Check current limit
curl http://localhost:8000/health/detailed

# Maximum file size is 100MB by default
# For larger files, increase MAX_FILE_SIZE_MB environment variable
```

#### B. Unsupported File Type
**Supported formats:**
- CSV (`.csv`)
- PDF (`.pdf`) 
- DOCX (`.docx`)
- TXT (`.txt`)
- JSON (`.json`)
- HTML (`.html`)
- Markdown (`.md`)

#### C. MinIO Storage Issues
**Check Docker containers:**
```bash
sudo docker ps | grep minio
sudo docker logs adaapt-ai-minio-1
```

### 3. Authentication Problems

**Symptoms:**
- 401 Unauthorized
- Token expired errors

**Solutions:**

#### A. Token Expired
```bash
# Get new token
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin@adaapt.ai&password=admin123"
```

#### B. Invalid Credentials
**Default credentials:**
- Username: `admin@adaapt.ai`
- Password: `admin123`

If changed, check your `.env` file or database.

### 4. Database Connection Issues

**Symptoms:**
- Health check shows database: "unhealthy"
- 500 errors on API calls
- Connection timeout errors

**Solutions:**

#### A. PostgreSQL Not Running
```bash
# Check Docker containers
sudo docker ps | grep postgres

# Start if stopped
sudo docker-compose up -d postgres

# Check logs
sudo docker logs adaapt-ai-postgres-1
```

#### B. Database Not Initialized
```bash
# Initialize database
python setup_db.py

# Or via Docker
sudo docker-compose exec app python setup_db.py
```

### 5. Vector Search Issues

**Symptoms:**
- Search returns empty results despite having documents
- Similarity scores always negative
- ChromaDB connection errors

**Solutions:**

#### A. ChromaDB Directory Permissions
```bash
# Check ChromaDB directory
ls -la chroma_db/

# Fix permissions if needed
sudo chown -R $(whoami) chroma_db/
chmod -R 755 chroma_db/
```

#### B. Embedding Model Download Issues
```bash
# Check if model can be loaded
python -c "
from sentence_transformers import SentenceTransformer
model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
print('Model loaded successfully')
"
```

### 6. Docker Issues

**Symptoms:**
- Containers not starting
- Port conflicts
- Volume mount issues

**Solutions:**

#### A. Port Already in Use
```bash
# Check what's using port 8000
sudo lsof -i :8000

# Kill process or change port in docker-compose.yml
```

#### B. Container Startup Failures
```bash
# Check container logs
sudo docker logs adaapt-ai-app-1

# Restart specific container
sudo docker restart adaapt-ai-app-1

# Rebuild if code changed
sudo docker-compose build app
sudo docker-compose up -d
```

#### C. Volume Permission Issues
```bash
# Check volume mounts
sudo docker-compose exec app ls -la /app

# Fix ownership
sudo chown -R 1000:1000 .
```

## 🔍 Diagnostic Commands

### System Health Check
```bash
# Quick health check
curl http://localhost:8000/health

# Detailed health with all services
curl http://localhost:8000/health/detailed

# Check all Docker containers
sudo docker-compose ps
```

### Database Diagnostics
```bash
# Check database connectivity
sudo docker-compose exec postgres psql -U adaapt -d adaapt_kb -c "SELECT COUNT(*) FROM users;"

# Check document count
sudo docker-compose exec postgres psql -U adaapt -d adaapt_kb -c "SELECT COUNT(*) FROM documents;"

# Check processing status distribution
sudo docker-compose exec postgres psql -U adaapt -d adaapt_kb -c "
SELECT status, COUNT(*) 
FROM documents 
GROUP BY status;
"
```

### Vector Database Diagnostics
```bash
# Check ChromaDB collections
python -c "
import chromadb
client = chromadb.PersistentClient(path='./chroma_db')
collections = client.list_collections()
for col in collections:
    print(f'{col.name}: {col.count()} chunks')
"
```

### Log Analysis
```bash
# App logs
sudo docker logs --tail 50 adaapt-ai-app-1

# Database logs  
sudo docker logs --tail 50 adaapt-ai-postgres-1

# Follow live logs
sudo docker logs -f adaapt-ai-app-1
```

## ⚡ Performance Issues

### Slow Document Processing
**Causes:**
- Large files
- Complex document structure
- Resource constraints

**Solutions:**
```bash
# Check resource usage
sudo docker stats

# Increase processing resources
# Edit docker-compose.yml:
# services:
#   app:
#     deploy:
#       resources:
#         limits:
#           memory: 4G
#           cpus: '2'
```

### Slow Search Responses
**Causes:**
- Large vector database
- High similarity thresholds
- Network latency

**Solutions:**
```bash
# Optimize search parameters
{
  "query": "your query",
  "limit": 5,  # Reduce from default 10
  "similarity_threshold": 0.3  # Lower threshold
}

# Check ChromaDB performance
# Monitor search_time_ms in responses
```

## 🛠️ Recovery Procedures

### Reset Vector Database
```bash
# Stop application
sudo docker-compose stop app

# Remove ChromaDB data
rm -rf chroma_db/

# Restart and reprocess documents
sudo docker-compose up -d

# Documents will be automatically reprocessed
```

### Reset Entire System
```bash
# Stop all services
sudo docker-compose down

# Remove all data
sudo docker-compose down -v

# Remove images
sudo docker-compose down --rmi all

# Start fresh
sudo docker-compose up -d
python setup_db.py
```

### Backup & Restore
```bash
# Backup PostgreSQL
sudo docker-compose exec postgres pg_dump -U adaapt adaapt_kb > backup.sql

# Backup ChromaDB
tar -czf chroma_backup.tar.gz chroma_db/

# Restore PostgreSQL
sudo docker-compose exec -T postgres psql -U adaapt adaapt_kb < backup.sql

# Restore ChromaDB
tar -xzf chroma_backup.tar.gz
```

## 📞 Getting Help

### Log Collection for Support
```bash
# Collect all relevant logs
mkdir support_logs
sudo docker logs adaapt-ai-app-1 > support_logs/app.log 2>&1
sudo docker logs adaapt-ai-postgres-1 > support_logs/db.log 2>&1
sudo docker logs adaapt-ai-minio-1 > support_logs/storage.log 2>&1

# System info
sudo docker-compose ps > support_logs/containers.txt
curl http://localhost:8000/health/detailed > support_logs/health.json 2>&1

# Create archive
tar -czf support_logs.tar.gz support_logs/
```

### Configuration Check
```bash
# Environment variables
env | grep -E "(POSTGRES|OPENROUTER|CHROMA)" > config_check.txt

# Docker compose version
sudo docker-compose version >> config_check.txt

# Available resources
free -h >> config_check.txt
df -h >> config_check.txt
```

## 🎯 Success Verification

After applying fixes, verify the system is working:

```bash
# 1. Health Check
curl http://localhost:8000/health

# 2. Authentication
TOKEN=$(curl -s -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin@adaapt.ai&password=admin123" | \
  python -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# 3. Vector Database Check
curl -s -X GET "http://localhost:8000/api/v1/chat/embeddings/stats" \
  -H "Authorization: Bearer $TOKEN" | \
  python -c "import sys,json; data=json.load(sys.stdin); print(f'Total chunks: {data[\"total_chunks\"]}')"

# 4. Chat Test
curl -s -X POST "http://localhost:8000/api/v1/chat/ask" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question": "Test question", "limit": 1}' | \
  python -c "import sys,json; data=json.load(sys.stdin); print(f'Context used: {data[\"context_used\"]}')"
```

**Expected output:**
- Health: `"status": "healthy"`
- Total chunks: `> 0`
- Context used: `true` (if you have uploaded documents)

If all checks pass, your system is fully operational! 🎉