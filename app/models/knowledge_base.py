"""
Knowledge base models for document storage and management
"""
from datetime import datetime
from enum import Enum
from typing import Optional
from sqlalchemy import (
    Boolean, DateTime, String, Text, Integer, Float, 
    LargeBinary, ForeignKey, JSON, Index
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship
import uuid

from app.core.database import Base


class ProcessingStatus(str, Enum):
    """Status of document processing"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    ARCHIVED = "archived"


class DocumentType(str, Enum):
    """Types of documents that can be ingested"""
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    CSV = "csv"
    JSON = "json"
    MARKDOWN = "md"
    HTML = "html"
    OTHER = "other"


class KnowledgeDomain(Base):
    """Knowledge base domains (sales, finance, etc.)"""
    
    __tablename__ = "knowledge_domains"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4,
        index=True
    )
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    
    # Domain configuration
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    embedding_model: Mapped[str] = mapped_column(String(255), nullable=True)
    chunk_size: Mapped[int] = mapped_column(Integer, default=1000)
    chunk_overlap: Mapped[int] = mapped_column(Integer, default=200)
    
    # Access control
    allowed_roles: Mapped[list] = mapped_column(ARRAY(String), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )
    
    # Relationships
    documents: Mapped[list["Document"]] = relationship("Document", back_populates="domain")
    
    def __repr__(self) -> str:
        return f"<KnowledgeDomain(name={self.name}, active={self.is_active})>"


class Document(Base):
    """Document metadata and processing information"""
    
    __tablename__ = "documents"
    __table_args__ = (
        Index('ix_documents_domain_status', 'domain_id', 'status'),
        Index('ix_documents_created_at', 'created_at'),
    )
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4,
        index=True
    )
    
    # Document identification
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)  # S3/MinIO path
    
    # Document metadata
    document_type: Mapped[DocumentType] = mapped_column(String(20), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)  # Size in bytes
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # SHA-256 hash
    
    # Content information
    title: Mapped[str] = mapped_column(String(500), nullable=True)
    author: Mapped[str] = mapped_column(String(255), nullable=True)
    language: Mapped[str] = mapped_column(String(10), default="en")
    
    # Processing information
    status: Mapped[ProcessingStatus] = mapped_column(String(20), default=ProcessingStatus.PENDING)
    processing_error: Mapped[str] = mapped_column(Text, nullable=True)
    extraction_method: Mapped[str] = mapped_column(String(100), nullable=True)
    
    # Domain association
    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("knowledge_domains.id"),
        nullable=False,
        index=True
    )
    
    # User tracking
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("users.id"),
        nullable=False
    )
    
    # Statistics
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    character_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Additional metadata (JSON field for flexible metadata)
    extra_metadata: Mapped[dict] = mapped_column(JSON, nullable=True)
    
    # Relationships
    domain: Mapped[KnowledgeDomain] = relationship("KnowledgeDomain", back_populates="documents")
    chunks: Mapped[list["DocumentChunk"]] = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<Document(filename={self.filename}, status={self.status}, domain={self.domain_id})>"


class DocumentChunk(Base):
    """Text chunks extracted from documents for embedding and retrieval"""
    
    __tablename__ = "document_chunks"
    __table_args__ = (
        Index('ix_chunks_document_sequence', 'document_id', 'sequence_number'),
        Index('ix_chunks_domain', 'domain_id'),
    )
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4,
        index=True
    )
    
    # Document association
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("documents.id"),
        nullable=False,
        index=True
    )
    
    # Domain for quick filtering
    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("knowledge_domains.id"),
        nullable=False,
        index=True
    )
    
    # Chunk content
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    
    # Chunk metadata
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    start_char: Mapped[int] = mapped_column(Integer, nullable=True)
    end_char: Mapped[int] = mapped_column(Integer, nullable=True)
    chunk_size: Mapped[int] = mapped_column(Integer, nullable=False)
    
    # Page/section information (if available)
    page_number: Mapped[int] = mapped_column(Integer, nullable=True)
    section_title: Mapped[str] = mapped_column(String(500), nullable=True)
    
    # Vector information
    embedding_id: Mapped[str] = mapped_column(String(255), nullable=True)  # ChromaDB ID
    embedding_model: Mapped[str] = mapped_column(String(255), nullable=True)
    
    # Additional metadata
    extra_metadata: Mapped[dict] = mapped_column(JSON, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationships
    document: Mapped[Document] = relationship("Document", back_populates="chunks")
    domain: Mapped[KnowledgeDomain] = relationship("KnowledgeDomain")
    
    def __repr__(self) -> str:
        return f"<DocumentChunk(id={self.id}, document={self.document_id}, sequence={self.sequence_number})>"


class IngestionJob(Base):
    """Track batch ingestion jobs"""
    
    __tablename__ = "ingestion_jobs"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4,
        index=True
    )
    
    # Job information
    job_name: Mapped[str] = mapped_column(String(255), nullable=False)
    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("knowledge_domains.id"),
        nullable=False
    )
    
    # User tracking
    started_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("users.id"),
        nullable=False
    )
    
    # Job status
    status: Mapped[ProcessingStatus] = mapped_column(String(20), default=ProcessingStatus.PENDING)
    progress: Mapped[float] = mapped_column(Float, default=0.0)  # 0.0 to 1.0
    
    # Statistics
    total_files: Mapped[int] = mapped_column(Integer, default=0)
    processed_files: Mapped[int] = mapped_column(Integer, default=0)
    failed_files: Mapped[int] = mapped_column(Integer, default=0)
    total_chunks: Mapped[int] = mapped_column(Integer, default=0)
    
    # Error tracking
    error_message: Mapped[str] = mapped_column(Text, nullable=True)
    error_details: Mapped[dict] = mapped_column(JSON, nullable=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Job configuration
    config: Mapped[dict] = mapped_column(JSON, nullable=True)
    
    def __repr__(self) -> str:
        return f"<IngestionJob(name={self.job_name}, status={self.status}, progress={self.progress})>" 