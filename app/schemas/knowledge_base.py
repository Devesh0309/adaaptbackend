"""
Pydantic schemas for knowledge base operations
"""
from datetime import datetime
from typing import Dict, List, Optional, Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.knowledge_base import ProcessingStatus, DocumentType


# Domain schemas
class KnowledgeDomainBase(BaseModel):
    """Base domain schema"""
    name: str = Field(..., min_length=1, max_length=100, pattern="^[a-z_]+$")
    display_name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    is_active: bool = True
    embedding_model: Optional[str] = None
    chunk_size: int = Field(default=1000, ge=100, le=4000)
    chunk_overlap: int = Field(default=200, ge=0, le=1000)
    allowed_roles: Optional[List[str]] = None


class KnowledgeDomainCreate(KnowledgeDomainBase):
    """Schema for creating a knowledge domain"""
    pass


class KnowledgeDomainUpdate(BaseModel):
    """Schema for updating a knowledge domain"""
    display_name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None
    embedding_model: Optional[str] = None
    chunk_size: Optional[int] = Field(None, ge=100, le=4000)
    chunk_overlap: Optional[int] = Field(None, ge=0, le=1000)
    allowed_roles: Optional[List[str]] = None


class KnowledgeDomain(KnowledgeDomainBase):
    """Knowledge domain response schema"""
    id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# Document schemas
class DocumentBase(BaseModel):
    """Base document schema"""
    title: Optional[str] = None
    author: Optional[str] = None
    language: str = "en"


class DocumentCreate(DocumentBase):
    """Schema for document creation"""
    domain_id: UUID


class DocumentUpdate(BaseModel):
    """Schema for document updates"""
    title: Optional[str] = None
    author: Optional[str] = None
    language: Optional[str] = None


class DocumentMetadata(BaseModel):
    """Document metadata schema"""
    filename: str
    original_filename: str
    file_size: int
    mime_type: str
    document_type: DocumentType
    file_hash: str


class Document(DocumentBase):
    """Document response schema"""
    id: UUID
    filename: str
    original_filename: str
    file_path: str
    document_type: DocumentType
    mime_type: str
    file_size: int
    file_hash: str
    status: ProcessingStatus
    processing_error: Optional[str] = None
    extraction_method: Optional[str] = None
    domain_id: UUID
    uploaded_by: UUID
    chunk_count: int
    word_count: int
    character_count: int
    created_at: datetime
    updated_at: datetime
    processed_at: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class DocumentSummary(BaseModel):
    """Simplified document schema for listings"""
    id: UUID
    filename: str
    title: Optional[str] = None
    document_type: DocumentType
    status: ProcessingStatus
    file_size: int
    chunk_count: int
    created_at: datetime
    domain_id: UUID

    class Config:
        from_attributes = True


# Chunk schemas
class DocumentChunkBase(BaseModel):
    """Base document chunk schema"""
    content: str = Field(..., min_length=1)
    sequence_number: int = Field(..., ge=0)
    start_char: Optional[int] = None
    end_char: Optional[int] = None
    page_number: Optional[int] = None
    section_title: Optional[str] = None


class DocumentChunkCreate(DocumentChunkBase):
    """Schema for creating document chunks"""
    document_id: UUID
    domain_id: UUID


class DocumentChunk(DocumentChunkBase):
    """Document chunk response schema"""
    id: UUID
    document_id: UUID
    domain_id: UUID
    content_hash: str
    chunk_size: int
    embedding_id: Optional[str] = None
    embedding_model: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


# Ingestion schemas
class IngestionJobCreate(BaseModel):
    """Schema for creating ingestion jobs"""
    job_name: str = Field(..., min_length=1, max_length=255)
    domain_id: UUID
    config: Optional[Dict[str, Any]] = None


class IngestionJobUpdate(BaseModel):
    """Schema for updating ingestion jobs"""
    status: Optional[ProcessingStatus] = None
    progress: Optional[float] = Field(None, ge=0.0, le=1.0)
    error_message: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None


class IngestionJob(BaseModel):
    """Ingestion job response schema"""
    id: UUID
    job_name: str
    domain_id: UUID
    started_by: UUID
    status: ProcessingStatus
    progress: float
    total_files: int
    processed_files: int
    failed_files: int
    total_chunks: int
    error_message: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    config: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


# File upload schemas
class FileUploadResponse(BaseModel):
    """Response for file upload"""
    document_id: UUID
    filename: str
    file_size: int
    status: str
    message: str


class BatchUploadRequest(BaseModel):
    """Request for batch file upload"""
    domain_id: UUID
    job_name: str
    chunk_size: Optional[int] = Field(None, ge=100, le=4000)
    chunk_overlap: Optional[int] = Field(None, ge=0, le=1000)
    embedding_model: Optional[str] = None


class BatchUploadResponse(BaseModel):
    """Response for batch upload"""
    job_id: UUID
    job_name: str
    total_files: int
    status: str
    message: str


# Search and query schemas
class SearchRequest(BaseModel):
    """Request for knowledge base search"""
    query: str = Field(..., min_length=1, max_length=1000)
    domain_ids: Optional[List[UUID]] = None
    limit: int = Field(default=10, ge=1, le=100)
    similarity_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    include_metadata: bool = False


class SearchResult(BaseModel):
    """Single search result"""
    chunk_id: UUID
    document_id: UUID
    domain_id: UUID
    content: str
    similarity_score: float
    document_filename: str
    document_title: Optional[str] = None
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class SearchResponse(BaseModel):
    """Search response with results"""
    query: str
    results: List[SearchResult]
    total_results: int
    search_time_ms: float


# Statistics schemas
class DomainStats(BaseModel):
    """Statistics for a knowledge domain"""
    domain_id: UUID
    domain_name: str
    total_documents: int
    total_chunks: int
    total_size_bytes: int
    active_documents: int
    failed_documents: int
    last_ingestion: Optional[datetime] = None


class SystemStats(BaseModel):
    """Overall system statistics"""
    total_domains: int
    total_documents: int
    total_chunks: int
    total_size_bytes: int
    active_ingestion_jobs: int
    domains: List[DomainStats]


# Configuration schemas
class ChunkingConfig(BaseModel):
    """Configuration for text chunking"""
    chunk_size: int = Field(default=1000, ge=100, le=4000)
    chunk_overlap: int = Field(default=200, ge=0, le=1000)
    separators: Optional[List[str]] = None

    @field_validator('chunk_overlap')
    @classmethod
    def validate_overlap(cls, v, values):
        if 'chunk_size' in values and v >= values['chunk_size']:
            raise ValueError('chunk_overlap must be less than chunk_size')
        return v


class EmbeddingConfig(BaseModel):
    """Configuration for embedding generation"""
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    dimension: int = 384
    normalize_embeddings: bool = True


class ProcessingConfig(BaseModel):
    """Configuration for document processing"""
    chunking: ChunkingConfig = ChunkingConfig()
    embedding: EmbeddingConfig = EmbeddingConfig()
    extract_metadata: bool = True
    ocr_enabled: bool = False 