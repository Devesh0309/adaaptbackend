"""
Knowledge base ingestion service
"""
import hashlib
import mimetypes
import os
import tempfile
from datetime import datetime
from typing import List, Optional, Dict, Any
from uuid import UUID, uuid4

import aiofiles
import structlog
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.knowledge_base import (
    Document, DocumentChunk, KnowledgeDomain, IngestionJob,
    ProcessingStatus, DocumentType
)
from app.schemas.knowledge_base import SearchResult
from app.services.processing import DocumentProcessor

logger = structlog.get_logger()


class IngestionService:
    """Service for handling document ingestion and knowledge base operations"""
    
    def __init__(self):
        self.document_processor = DocumentProcessor()
    
    async def create_document_from_upload(
        self,
        db: AsyncSession,
        file: UploadFile,
        domain_id: UUID,
        user_id: UUID,
        title: Optional[str] = None,
        author: Optional[str] = None,
        language: str = "en"
    ) -> Document:
        """
        Create a document record from an uploaded file
        """
        
        # Read file content for hash calculation
        file_content = await file.read()
        await file.seek(0)  # Reset file pointer
        
        # Calculate file hash
        file_hash = hashlib.sha256(file_content).hexdigest()
        
        # Determine document type
        mime_type, _ = mimetypes.guess_type(file.filename)
        if not mime_type:
            mime_type = "application/octet-stream"
        
        document_type = self._get_document_type_from_mime(mime_type)
        
        # Generate unique filename
        file_extension = os.path.splitext(file.filename)[1]
        unique_filename = f"{uuid4()}{file_extension}"
        
        # Store file in MinIO
        file_path = f"documents/{domain_id}/{unique_filename}"
        
        # Save file to MinIO and temporarily for processing
        await self._upload_to_minio(file_content, file_path)
        temp_file_path = await self._save_temp_file(file_content, unique_filename)
        
        try:
            # Create document record
            document = Document(
                filename=unique_filename,
                original_filename=file.filename,
                file_path=file_path,
                document_type=document_type,
                mime_type=mime_type,
                file_size=len(file_content),
                file_hash=file_hash,
                title=title or file.filename,
                author=author,
                language=language,
                domain_id=domain_id,
                uploaded_by=user_id,
                status=ProcessingStatus.PENDING
            )
            
            db.add(document)
            await db.commit()
            await db.refresh(document)
            
            logger.info(
                "Document record created",
                document_id=document.id,
                filename=file.filename,
                file_size=len(file_content),
                hash=file_hash
            )
            
            return document
            
        except Exception as e:
            await db.rollback()
            # Clean up temp file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
            raise e
    
    async def process_document_async(
        self,
        document_id: UUID,
        chunk_size: int = 1000,
        chunk_overlap: int = 200
    ):
        """
        Process a document asynchronously (background task)
        """
        
        from app.core.database import AsyncSessionLocal
        
        async with AsyncSessionLocal() as db:
            try:
                # Get document
                result = await db.execute(
                    select(Document).where(Document.id == document_id)
                )
                document = result.scalar_one_or_none()
                
                if not document:
                    logger.error("Document not found for processing", document_id=document_id)
                    return
                
                # Update status to processing
                await db.execute(
                    update(Document)
                    .where(Document.id == document_id)
                    .values(status=ProcessingStatus.PROCESSING)
                )
                await db.commit()
                
                # Process document
                chunks = await self.document_processor.process_document(
                    document=document,
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap
                )
                
                # Save chunks to database
                await self._save_document_chunks(db, document_id, chunks)
                
                # Store embeddings in ChromaDB
                from app.services.embedding import embedding_service
                embedding_success = embedding_service.store_document_chunks(
                    domain_id=str(document.domain_id),
                    document_id=str(document_id),
                    chunks=chunks
                )
                
                if not embedding_success:
                    logger.warning(
                        "Failed to store embeddings for document",
                        document_id=document_id
                    )
                
                # Update document status
                await db.execute(
                    update(Document)
                    .where(Document.id == document_id)
                    .values(
                        status=ProcessingStatus.COMPLETED,
                        processed_at=datetime.utcnow(),
                        chunk_count=len(chunks),
                        word_count=sum(chunk.get('word_count', 0) for chunk in chunks),
                        character_count=sum(chunk.get('character_count', 0) for chunk in chunks)
                    )
                )
                await db.commit()
                
                logger.info(
                    "Document processed successfully",
                    document_id=document_id,
                    chunk_count=len(chunks)
                )
                
            except Exception as e:
                logger.error(
                    "Document processing failed",
                    document_id=document_id,
                    error=str(e)
                )
                
                # Update document status to failed
                await db.execute(
                    update(Document)
                    .where(Document.id == document_id)
                    .values(
                        status=ProcessingStatus.FAILED,
                        processing_error=str(e)
                    )
                )
                await db.commit()
    
    async def create_batch_ingestion_job(
        self,
        db: AsyncSession,
        job_name: str,
        domain_id: UUID,
        user_id: UUID,
        total_files: int,
        config: Optional[Dict[str, Any]] = None
    ) -> IngestionJob:
        """
        Create a batch ingestion job
        """
        
        job = IngestionJob(
            job_name=job_name,
            domain_id=domain_id,
            started_by=user_id,
            total_files=total_files,
            config=config or {}
        )
        
        db.add(job)
        await db.commit()
        await db.refresh(job)
        
        return job
    
    async def process_batch_ingestion_async(
        self,
        job_id: UUID,
        files: List[UploadFile]
    ):
        """
        Process batch ingestion job asynchronously
        """
        
        from app.core.database import AsyncSessionLocal
        
        async with AsyncSessionLocal() as db:
            try:
                # Get job
                result = await db.execute(
                    select(IngestionJob).where(IngestionJob.id == job_id)
                )
                job = result.scalar_one_or_none()
                
                if not job:
                    logger.error("Ingestion job not found", job_id=job_id)
                    return
                
                # Update job status
                await db.execute(
                    update(IngestionJob)
                    .where(IngestionJob.id == job_id)
                    .values(
                        status=ProcessingStatus.PROCESSING,
                        started_at=datetime.utcnow()
                    )
                )
                await db.commit()
                
                processed_files = 0
                failed_files = 0
                total_chunks = 0
                
                for file in files:
                    try:
                        # Create document
                        document = await self.create_document_from_upload(
                            db=db,
                            file=file,
                            domain_id=job.domain_id,
                            user_id=job.started_by
                        )
                        
                        # Process document
                        chunks = await self.document_processor.process_document(
                            document=document,
                            chunk_size=job.config.get('chunk_size', 1000),
                            chunk_overlap=job.config.get('chunk_overlap', 200)
                        )
                        
                        # Save chunks
                        await self._save_document_chunks(db, document.id, chunks)
                        
                        # Store embeddings in ChromaDB
                        from app.services.embedding import embedding_service
                        embedding_success = embedding_service.store_document_chunks(
                            domain_id=str(document.domain_id),
                            document_id=str(document.id),
                            chunks=chunks
                        )
                        
                        if not embedding_success:
                            logger.warning(
                                "Failed to store embeddings for batch document",
                                document_id=document.id
                            )
                        
                        # Update document
                        await db.execute(
                            update(Document)
                            .where(Document.id == document.id)
                            .values(
                                status=ProcessingStatus.COMPLETED,
                                processed_at=datetime.utcnow(),
                                chunk_count=len(chunks)
                            )
                        )
                        
                        processed_files += 1
                        total_chunks += len(chunks)
                        
                    except Exception as e:
                        logger.error(
                            "Failed to process file in batch",
                            filename=file.filename,
                            error=str(e)
                        )
                        failed_files += 1
                    
                    # Update progress
                    progress = (processed_files + failed_files) / len(files)
                    await db.execute(
                        update(IngestionJob)
                        .where(IngestionJob.id == job_id)
                        .values(
                            progress=progress,
                            processed_files=processed_files,
                            failed_files=failed_files,
                            total_chunks=total_chunks
                        )
                    )
                    await db.commit()
                
                # Complete job
                await db.execute(
                    update(IngestionJob)
                    .where(IngestionJob.id == job_id)
                    .values(
                        status=ProcessingStatus.COMPLETED,
                        completed_at=datetime.utcnow(),
                        progress=1.0
                    )
                )
                await db.commit()
                
                logger.info(
                    "Batch ingestion completed",
                    job_id=job_id,
                    processed_files=processed_files,
                    failed_files=failed_files,
                    total_chunks=total_chunks
                )
                
            except Exception as e:
                logger.error("Batch ingestion failed", job_id=job_id, error=str(e))
                
                await db.execute(
                    update(IngestionJob)
                    .where(IngestionJob.id == job_id)
                    .values(
                        status=ProcessingStatus.FAILED,
                        error_message=str(e),
                        completed_at=datetime.utcnow()
                    )
                )
                await db.commit()
    
    async def delete_document(self, db: AsyncSession, document_id: UUID):
        """
        Delete a document and all its chunks
        """
        
        # Delete document (cascades to chunks)
        await db.execute(delete(Document).where(Document.id == document_id))
        await db.commit()
        
        logger.info("Document deleted", document_id=document_id)
    
    async def search_knowledge_base(
        self,
        query: str,
        domain_ids: Optional[List[UUID]] = None,
        limit: int = 10,
        similarity_threshold: float = 0.7,
        include_metadata: bool = False,
        db: AsyncSession = None
    ) -> List[SearchResult]:
        """
        Search the knowledge base using semantic similarity
        
        This is a placeholder implementation - in production this would
        use ChromaDB or another vector database for semantic search.
        """
        
        # Use ChromaDB vector search instead of placeholder text search
        from app.services.embedding import embedding_service
        
        try:
            # Convert domain_ids to strings for embedding service
            domain_id_strings = [str(domain_id) for domain_id in (domain_ids or [])]
            
            # Search using vector embeddings with domain access validation
            results = embedding_service.search_similar_chunks(
                query=query,
                domain_ids=domain_id_strings,
                limit=limit,
                similarity_threshold=similarity_threshold,
                allowed_domain_ids=domain_id_strings  # Pass same list for validation
            )
            
            # Convert to search results
            search_results = []
            for result in results:
                # Get document info from database
                doc_result = await db.execute(
                    select(Document).where(Document.id == result['document_id'])
                )
                document = doc_result.scalar_one_or_none()
                
                if document:
                    search_results.append(SearchResult(
                        chunk_id=result.get('chunk_id'),
                        document_id=result['document_id'],
                        domain_id=result['domain_id'],
                        content=result['content'],
                        similarity_score=result.get('similarity_score', 0.0),
                        document_filename=document.filename,
                        document_title=document.title,
                        page_number=result.get('page_number'),
                        section_title=result.get('section_title'),
                        metadata=result.get('metadata') if include_metadata else None
                    ))
            
            return search_results
            
        except Exception as e:
            logger.warning(
                "Vector search failed, falling back to text search",
                error=str(e)
            )
            
            # Fallback to simple text search
            query_builder = select(DocumentChunk).join(Document)
            
            if domain_ids:
                query_builder = query_builder.where(DocumentChunk.domain_id.in_(domain_ids))
            
            query_builder = query_builder.where(
                DocumentChunk.content.ilike(f"%{query}%")
            ).limit(limit)
            
            result = await db.execute(query_builder)
            chunks = result.scalars().all()
            
            # Convert to search results
            search_results = []
            for chunk in chunks:
                doc_result = await db.execute(
                    select(Document).where(Document.id == chunk.document_id)
                )
                document = doc_result.scalar_one()
                
                search_results.append(SearchResult(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    domain_id=chunk.domain_id,
                    content=chunk.content,
                    similarity_score=0.8,  # Placeholder score
                    document_filename=document.filename,
                    document_title=document.title,
                    page_number=chunk.page_number,
                    section_title=chunk.section_title,
                    metadata=chunk.extra_metadata if include_metadata else None
                ))
            
            return search_results
    
    async def _save_document_chunks(
        self,
        db: AsyncSession,
        document_id: UUID,
        chunks: List[Dict[str, Any]]
    ):
        """
        Save document chunks to database
        """
        
        chunk_objects = []
        for i, chunk_data in enumerate(chunks):
            chunk = DocumentChunk(
                document_id=document_id,
                domain_id=chunk_data['domain_id'],
                content=chunk_data['content'],
                content_hash=hashlib.sha256(chunk_data['content'].encode()).hexdigest(),
                sequence_number=i,
                start_char=chunk_data.get('start_char'),
                end_char=chunk_data.get('end_char'),
                chunk_size=len(chunk_data['content']),
                page_number=chunk_data.get('page_number'),
                section_title=chunk_data.get('section_title'),
                metadata=chunk_data.get('metadata')
            )
            chunk_objects.append(chunk)
        
        db.add_all(chunk_objects)
        await db.commit()
    
    def _get_document_type_from_mime(self, mime_type: str) -> DocumentType:
        """
        Determine document type from MIME type
        """
        
        mime_type_mapping = {
            "application/pdf": DocumentType.PDF,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": DocumentType.DOCX,
            "application/msword": DocumentType.DOCX,
            "text/plain": DocumentType.TXT,
            "text/csv": DocumentType.CSV,
            "application/json": DocumentType.JSON,
            "text/markdown": DocumentType.MARKDOWN,
            "text/html": DocumentType.HTML
        }
        
        return mime_type_mapping.get(mime_type, DocumentType.OTHER)
    
    async def _upload_to_minio(self, content: bytes, file_path: str) -> None:
        """
        Upload file content to MinIO storage
        """
        try:
            from minio import Minio
            import io
            
            # Initialize MinIO client
            minio_client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE
            )
            
            # Upload file to bucket
            data = io.BytesIO(content)
            minio_client.put_object(
                settings.KNOWLEDGE_BASE_BUCKET,
                file_path,
                data,
                length=len(content)
            )
            
            logger.info("File uploaded to MinIO", file_path=file_path, size=len(content))
            
        except Exception as e:
            logger.error("Failed to upload file to MinIO", error=str(e), file_path=file_path)
            raise e
    
    async def _save_temp_file(self, content: bytes, filename: str) -> str:
        """
        Save file content to temporary location
        """
        
        temp_dir = tempfile.gettempdir()
        temp_path = os.path.join(temp_dir, filename)
        
        async with aiofiles.open(temp_path, 'wb') as f:
            await f.write(content)
        
        return temp_path 
