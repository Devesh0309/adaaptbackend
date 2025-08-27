"""
Knowledge base ingestion endpoints for document upload and processing
"""
import asyncio
import hashlib
import mimetypes
import time
from typing import List, Optional
from uuid import UUID, uuid4

import aiofiles
import structlog
from fastapi import (
    APIRouter, Depends, File, Form, HTTPException, 
    UploadFile, status, BackgroundTasks, Query
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_active_user, get_db, check_domain_access, rate_limit_dependency, get_accessible_domain_ids
from app.core.config import settings
from app.models.user import User
from app.models.knowledge_base import (
    Document, DocumentChunk, KnowledgeDomain, IngestionJob,
    ProcessingStatus, DocumentType
)
from app.schemas.knowledge_base import (
    FileUploadResponse, BatchUploadRequest, BatchUploadResponse,
    Document as DocumentSchema, DocumentSummary, IngestionJob as IngestionJobSchema,
    SearchRequest, SearchResponse
)
from app.services.ingestion import IngestionService
from app.services.processing import DocumentProcessor

logger = structlog.get_logger()
router = APIRouter()


@router.post("/upload", response_model=FileUploadResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    domain_id: UUID = Form(...),
    title: Optional[str] = Form(None),
    author: Optional[str] = Form(None),
    language: str = Form("en"),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency)
):
    """
    Upload a single document to the knowledge base
    
    This endpoint allows authenticated users to upload documents to specific
    knowledge domains for processing and indexing.
    """
    
    # Check domain access
    domain = await check_domain_access(domain_id, current_user, db)
    
    # Validate file
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No file provided"
        )
    
    # Check file size
    if file.size and file.size > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds maximum limit of {settings.MAX_FILE_SIZE_MB}MB"
        )
    
    # Validate file type
    mime_type, _ = mimetypes.guess_type(file.filename)
    if mime_type not in settings.SUPPORTED_FILE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Supported types: {', '.join(settings.SUPPORTED_FILE_TYPES)}"
        )
    
    # Initialize ingestion service
    ingestion_service = IngestionService()
    
    try:
        # Create document record
        document = await ingestion_service.create_document_from_upload(
            db=db,
            file=file,
            domain_id=domain_id,
            user_id=current_user.id,
            title=title,
            author=author,
            language=language
        )
        
        # Start background processing
        background_tasks.add_task(
            ingestion_service.process_document_async,
            document.id,
            domain.chunk_size or settings.DEFAULT_CHUNK_SIZE,
            domain.chunk_overlap or settings.DEFAULT_CHUNK_OVERLAP
        )
        
        logger.info(
            "Document uploaded successfully",
            document_id=document.id,
            filename=file.filename,
            user_id=current_user.id,
            domain_id=domain_id
        )
        
        return FileUploadResponse(
            document_id=document.id,
            filename=file.filename,
            file_size=document.file_size,
            status="uploaded",
            message="Document uploaded successfully and queued for processing"
        )
        
    except Exception as e:
        logger.error("Document upload failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload document"
        )


@router.post("/batch-upload", response_model=BatchUploadResponse)
async def batch_upload_documents(
    background_tasks: BackgroundTasks,
    domain_id: UUID = Form(...),
    job_name: str = Form(...),
    chunk_size: Optional[int] = Form(None),
    chunk_overlap: Optional[int] = Form(None),
    files: List[UploadFile] = File(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency)
):
    """
    Batch upload multiple documents to the knowledge base
    
    Creates an ingestion job to process multiple files concurrently.
    """
    
    # Check domain access
    domain = await check_domain_access(domain_id, current_user, db)
    
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No files provided"
        )
    
    # Validate files
    total_size = 0
    for file in files:
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="One or more files have no filename"
            )
        
        if file.size:
            total_size += file.size
            if file.size > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File {file.filename} exceeds maximum size limit"
                )
    
    # Initialize ingestion service
    ingestion_service = IngestionService()
    
    try:
        # Create ingestion job
        job = await ingestion_service.create_batch_ingestion_job(
            db=db,
            job_name=job_name,
            domain_id=domain_id,
            user_id=current_user.id,
            total_files=len(files),
            config={
                "chunk_size": chunk_size or domain.chunk_size or settings.DEFAULT_CHUNK_SIZE,
                "chunk_overlap": chunk_overlap or domain.chunk_overlap or settings.DEFAULT_CHUNK_OVERLAP,
                "total_size_bytes": total_size
            }
        )
        
        # Start background processing
        background_tasks.add_task(
            ingestion_service.process_batch_ingestion_async,
            job.id,
            files
        )
        
        logger.info(
            "Batch ingestion job created",
            job_id=job.id,
            job_name=job_name,
            file_count=len(files),
            user_id=current_user.id,
            domain_id=domain_id
        )
        
        return BatchUploadResponse(
            job_id=job.id,
            job_name=job_name,
            total_files=len(files),
            status="queued",
            message="Batch ingestion job created and queued for processing"
        )
        
    except Exception as e:
        logger.error("Batch upload failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create batch upload job"
        )


@router.get("/documents", response_model=List[DocumentSummary])
async def list_documents(
    domain_id: Optional[UUID] = Query(None, description="Filter by domain ID"),
    status: Optional[ProcessingStatus] = Query(None, description="Filter by processing status"),
    limit: int = Query(default=50, ge=1, le=200, description="Number of documents to return"),
    offset: int = Query(default=0, ge=0, description="Number of documents to skip"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List documents with optional filtering
    
    Returns a paginated list of documents accessible to the current user.
    """
    
    try:
        # Build query
        query = select(Document)
        
        # Apply domain filter and access control
        if domain_id:
            # Check domain access
            await check_domain_access(domain_id, current_user, db)
            query = query.where(Document.domain_id == domain_id)
        elif not current_user.is_superuser:
            # Limit to accessible domains for non-superusers
            if current_user.allowed_domains:
                import json
                allowed_domains = json.loads(current_user.allowed_domains)
                domain_query = select(KnowledgeDomain.id).where(
                    KnowledgeDomain.name.in_(allowed_domains)
                )
                domain_result = await db.execute(domain_query)
                allowed_domain_ids = [row[0] for row in domain_result.fetchall()]
                query = query.where(Document.domain_id.in_(allowed_domain_ids))
        
        # Apply status filter
        if status:
            query = query.where(Document.status == status)
        
        # Apply pagination
        query = query.offset(offset).limit(limit)
        query = query.order_by(Document.created_at.desc())
        
        # Execute query
        result = await db.execute(query)
        documents = result.scalars().all()
        
        return documents
        
    except Exception as e:
        logger.error("Failed to list documents", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve documents"
        )


@router.get("/documents/{document_id}", response_model=DocumentSchema)
async def get_document(
    document_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get detailed information about a specific document
    """
    
    try:
        # Get document with domain information
        query = select(Document).options(
            selectinload(Document.domain)
        ).where(Document.id == document_id)
        
        result = await db.execute(query)
        document = result.scalar_one_or_none()
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        # Check domain access
        await check_domain_access(document.domain_id, current_user, db)
        
        return document
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get document", document_id=document_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve document"
        )


@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a document and all its associated chunks
    """
    
    try:
        # Get document
        result = await db.execute(select(Document).where(Document.id == document_id))
        document = result.scalar_one_or_none()
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        # Check domain access
        await check_domain_access(document.domain_id, current_user, db)
        
        # Check ownership or admin rights
        if not current_user.is_superuser and document.uploaded_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to delete this document"
            )
        
        # Initialize ingestion service for cleanup
        ingestion_service = IngestionService()
        
        # Delete document (cascades to chunks)
        await ingestion_service.delete_document(db, document_id)
        
        logger.info(
            "Document deleted",
            document_id=document_id,
            filename=document.filename,
            user_id=current_user.id
        )
        
        return {"message": "Document deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to delete document", document_id=document_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete document"
        )


@router.get("/jobs", response_model=List[IngestionJobSchema])
async def list_ingestion_jobs(
    domain_id: Optional[UUID] = Query(None, description="Filter by domain ID"),
    status: Optional[ProcessingStatus] = Query(None, description="Filter by job status"),
    limit: int = Query(default=20, ge=1, le=100, description="Number of jobs to return"),
    offset: int = Query(default=0, ge=0, description="Number of jobs to skip"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List ingestion jobs with optional filtering
    """
    
    try:
        # Build query
        query = select(IngestionJob)
        
        # Apply domain filter and access control
        if domain_id:
            await check_domain_access(domain_id, current_user, db)
            query = query.where(IngestionJob.domain_id == domain_id)
        elif not current_user.is_superuser:
            # For non-superusers, only show their own jobs
            query = query.where(IngestionJob.started_by == current_user.id)
        
        # Apply status filter
        if status:
            query = query.where(IngestionJob.status == status)
        
        # Apply pagination
        query = query.offset(offset).limit(limit)
        query = query.order_by(IngestionJob.created_at.desc())
        
        # Execute query
        result = await db.execute(query)
        jobs = result.scalars().all()
        
        return jobs
        
    except Exception as e:
        logger.error("Failed to list ingestion jobs", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve ingestion jobs"
        )


@router.get("/jobs/{job_id}", response_model=IngestionJobSchema)
async def get_ingestion_job(
    job_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get detailed information about a specific ingestion job
    """
    
    try:
        result = await db.execute(select(IngestionJob).where(IngestionJob.id == job_id))
        job = result.scalar_one_or_none()
        
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ingestion job not found"
            )
        
        # Check domain access
        await check_domain_access(job.domain_id, current_user, db)
        
        # Check ownership or admin rights
        if not current_user.is_superuser and job.started_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to view this job"
            )
        
        return job
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get ingestion job", job_id=job_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve ingestion job"
        )


@router.post("/search", response_model=SearchResponse)
async def search_knowledge_base(
    request: SearchRequest,
    accessible_domain_ids: List[UUID] = Depends(get_accessible_domain_ids),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency)
):
    """
    Search the knowledge base using semantic similarity
    
    Performs vector search across document chunks to find relevant content.
    The search is restricted to domains the user has access to, ensuring
    proper domain-based access control and returning exactly 10 results
    from authorized domains only.
    """
    
    start_time = time.time()
    
    try:
        # Validate that we have accessible domains
        if not accessible_domain_ids:
            logger.warning(
                "No accessible domains for search",
                user_id=current_user.id,
                requested_domains=request.domain_ids
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No accessible domains found for search"
            )
        
        # If specific domains are requested, validate they are in the user's accessible list
        final_domain_ids = accessible_domain_ids
        if request.domain_ids:
            # Convert accessible_domain_ids to set for efficient lookup
            accessible_set = set(accessible_domain_ids)
            requested_set = set(request.domain_ids)
            
            # Check if all requested domains are accessible
            unauthorized_domains = requested_set - accessible_set
            if unauthorized_domains:
                logger.warning(
                    "Access denied to requested domains",
                    user_id=current_user.id,
                    unauthorized_domains=[str(d) for d in unauthorized_domains],
                    accessible_domains=[str(d) for d in accessible_domain_ids]
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied to domains: {[str(d) for d in unauthorized_domains]}"
                )
            
            # Use only the intersection of requested and accessible domains
            final_domain_ids = list(requested_set & accessible_set)
        
        # Convert UUIDs to strings for the embedding service
        domain_id_strings = [str(domain_id) for domain_id in final_domain_ids]
        
        logger.info(
            "Starting knowledge base search",
            user_id=current_user.id,
            query_length=len(request.query),
            domain_count=len(domain_id_strings),
            limit=request.limit,
            similarity_threshold=request.similarity_threshold
        )
        
        # Initialize ingestion service for search
        ingestion_service = IngestionService()
        
        # Perform search with only accessible domain IDs
        results = await ingestion_service.search_knowledge_base(
            query=request.query,
            domain_ids=final_domain_ids,  # Pass UUID objects to ingestion service
            limit=request.limit,
            similarity_threshold=request.similarity_threshold,
            include_metadata=request.include_metadata,
            db=db
        )
        
        search_time_ms = (time.time() - start_time) * 1000
        
        logger.info(
            "Knowledge base search completed",
            user_id=current_user.id,
            query=request.query[:100] + "..." if len(request.query) > 100 else request.query,
            results_count=len(results),
            domains_searched=len(domain_id_strings),
            search_time_ms=search_time_ms
        )
        
        return SearchResponse(
            query=request.query,
            results=results,
            total_results=len(results),
            search_time_ms=search_time_ms
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Knowledge base search failed", 
            user_id=current_user.id,
            query=request.query[:100] + "..." if len(request.query) > 100 else request.query,
            error=str(e)
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Search failed"
        ) 

