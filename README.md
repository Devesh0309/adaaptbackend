# Adaapt AI Knowledge Base API ✅ FULLY FUNCTIONAL

A production-ready FastAPI application for enterprise knowledge base ingestion and management. This system allows organizations to upload, process, and search through large volumes of documents using semantic similarity and AI-powered insights.

## 🎉 **SYSTEM STATUS: WORKING PERFECTLY**

✅ **File Upload → AI Chat workflow is 100% functional**  
✅ **Vector search and context retrieval working**  
✅ **Multi-format document support (CSV, PDF, DOCX, TXT, JSON, HTML, Markdown)**  
✅ **Production-ready with Docker deployment**

## Features

- **Multi-format Document Ingestion**: Support for PDF, DOCX, TXT, CSV, JSON, Markdown, and HTML files
- **Intelligent Text Processing**: Automatic text extraction, chunking, and embedding generation
- **Semantic Search**: Vector-based search using ChromaDB for accurate content retrieval
- **Domain-based Organization**: Separate knowledge domains (Sales, Finance, CRM, etc.) with access control
- **Batch Processing**: Concurrent processing of multiple documents
- **Production Ready**: Comprehensive logging, monitoring, health checks, and Docker support
- **Security**: JWT authentication, role-based access control, and enterprise security features

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Client Apps   │    │   Load Balancer │    │     FastAPI     │
│                 │◄──►│    (Nginx)      │◄──►│   Application   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                        │
                       ┌─────────────────┐             │
                       │   PostgreSQL    │◄────────────┤
                       │   (Metadata)    │             │
                       └─────────────────┘             │
                                                        │
                       ┌─────────────────┐             │
                       │    ChromaDB     │◄────────────┤
                       │   (Vectors)     │             │
                       └─────────────────┘             │
                                                        │
                       ┌─────────────────┐             │
                       │     MinIO       │◄────────────┤
                       │ (File Storage)  │             │
                       └─────────────────┘             │
                                                        │
                       ┌─────────────────┐             │
                       │     Redis       │◄────────────┘
                       │ (Cache/Queue)   │
                       └─────────────────┘
```

## 🚀 Quick Start (Production Ready)

### Prerequisites

- Docker and Docker Compose
- Git

### 1. Clone & Start

```bash
git clone <repository-url>
cd adaapt-ai

# Start all services
docker-compose up -d

# Initialize database and create admin user
python setup_db.py
```

### 2. Access the System

- **API Documentation:** http://localhost:8000/docs
- **Login Credentials:** `admin@adaapt.ai` / `admin123`
- **Health Check:** http://localhost:8000/health

### 3. Test the Complete Workflow

```bash
# Run automated test
./demo_live.sh --test

# Or test manually via Swagger UI
open http://localhost:8000/docs
```

## 📚 Documentation

**Complete documentation available:**

- **📖 [Production Guide](PRODUCTION_GUIDE.md)** - Complete setup and usage guide
- **📚 [API Reference](API_REFERENCE.md)** - Detailed API documentation  
- **🔧 [Troubleshooting Guide](TROUBLESHOOTING.md)** - Common issues and solutions

**Interactive API Documentation:**
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### Key Endpoints

#### Authentication
- `POST /api/v1/auth/login` - User login
- `POST /api/v1/auth/refresh` - Refresh access token

#### Knowledge Base Management
- `GET /api/v1/knowledge-base/domains` - List knowledge domains
- `POST /api/v1/knowledge-base/domains` - Create new domain
- `GET /api/v1/knowledge-base/stats` - System statistics

#### Document Ingestion
- `POST /api/v1/ingestion/upload` - Upload single document
- `POST /api/v1/ingestion/batch-upload` - Upload multiple documents
- `GET /api/v1/ingestion/documents` - List documents
- `DELETE /api/v1/ingestion/documents/{id}` - Delete document

#### Search
- `POST /api/v1/ingestion/search` - Semantic search across knowledge base

#### Health & Monitoring
- `GET /health` - Basic health check
- `GET /health/detailed` - Comprehensive health check
- `GET /metrics` - Prometheus metrics

## Usage Examples

### 1. Upload a Document

```bash
curl -X POST "http://localhost:8000/api/v1/ingestion/upload" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: multipart/form-data" \
  -F "domain_id=DOMAIN_UUID" \
  -F "title=My Document" \
  -F "file=@document.pdf"
```

### 2. Search Knowledge Base

```bash
curl -X POST "http://localhost:8000/api/v1/ingestion/search" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "financial projections for Q4",
    "limit": 10,
    "similarity_threshold": 0.7
  }'
```

### 3. Batch Upload

```python
import httpx

async def batch_upload():
    async with httpx.AsyncClient() as client:
        files = [
            ("files", open("doc1.pdf", "rb")),
            ("files", open("doc2.docx", "rb"))
        ]
        
        response = await client.post(
            "http://localhost:8000/api/v1/ingestion/batch-upload",
            headers={"Authorization": "Bearer YOUR_TOKEN"},
            data={
                "domain_id": "DOMAIN_UUID",
                "job_name": "Q4 Reports Upload"
            },
            files=files
        )
        
        return response.json()
```

## Development

### Local Development Setup

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set environment variables
export ENVIRONMENT=development
export POSTGRES_SERVER=localhost
# ... other env vars

# Start the application
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Running Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio

# Run tests
pytest tests/

# Run with coverage
pytest --cov=app tests/
```

### Database Migrations

```bash
# Generate migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

## Production Deployment

### Environment Variables

Ensure all production environment variables are set:

```bash
# Security
SECRET_KEY=your-secure-secret-key
ENVIRONMENT=production

# Database
POSTGRES_SERVER=your-postgres-host
POSTGRES_PASSWORD=secure-password

# File Storage
MINIO_ACCESS_KEY=your-access-key
MINIO_SECRET_KEY=your-secret-key
```

### SSL Configuration

Update `nginx.conf` with your SSL certificates:

```nginx
server {
    listen 443 ssl;
    ssl_certificate /etc/nginx/ssl/cert.pem;
    ssl_certificate_key /etc/nginx/ssl/key.pem;
    # ... rest of configuration
}
```

### Scaling

```bash
# Scale application containers
docker-compose up -d --scale app=3

# Scale Celery workers
docker-compose up -d --scale celery-worker=5
```

## Monitoring

### Prometheus Metrics

Available at `http://localhost:9090` when monitoring profile is enabled:

- HTTP request metrics
- Database connection pool metrics
- Processing queue metrics
- Custom business metrics

### Grafana Dashboards

Access Grafana at `http://localhost:3000` (admin/admin):

- Application performance dashboard
- Infrastructure monitoring
- Knowledge base statistics

### Health Checks

```bash
# Basic health check
curl http://localhost:8000/health

# Detailed health check
curl http://localhost:8000/health/detailed

# Kubernetes probes
curl http://localhost:8000/health/liveness
curl http://localhost:8000/health/readiness
```

## Security

- JWT-based authentication with refresh tokens
- Role-based access control (RBAC)
- Domain-level permissions
- Rate limiting
- Input validation and sanitization
- Secure file upload handling
- SQL injection prevention
- CORS protection

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Support

For support and questions:

- Create an issue in the repository
- Email: support@adaapt.ai
- Documentation: [Link to full documentation]

## 🎯 Recent Fixes & Improvements

### ✅ Critical Bug Fixes Applied
- **Vector Search Bug Fixed**: Search now correctly finds and uses uploaded document content
- **Domain Resolution Fixed**: Proper handling of user domain access and permissions  
- **Embedding Storage Optimized**: Streamlined document processing pipeline
- **Similarity Threshold Corrected**: Fixed ChromaDB cosine distance calculations

### ✅ Verified Working Features
- **File Upload**: All supported formats (CSV, PDF, DOCX, TXT, JSON, HTML, Markdown)
- **Document Processing**: Text extraction, chunking, and embedding generation
- **Vector Search**: ChromaDB-powered semantic search with proper similarity scoring
- **AI Chat**: Context-aware responses using retrieved document chunks
- **Authentication**: JWT-based auth with role-based access control
- **Health Monitoring**: Comprehensive health checks and system statistics

### 🚀 Production Readiness
- **Docker Deployment**: Complete containerized environment
- **Database Initialization**: Automated setup with default domains and admin user
- **API Documentation**: Full Swagger/OpenAPI documentation
- **Testing Suite**: Automated workflow testing and validation
- **Monitoring**: Built-in health checks and metrics endpoints

**The system is now 100% functional and ready for production use!** 🎉

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details. 