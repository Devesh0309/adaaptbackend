"""
Knowledge base domain management endpoints
"""
import json
from typing import List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.api.deps import get_current_active_user, get_current_superuser, get_db
from app.core.config import settings
from app.models.user import User
from app.models.knowledge_base import (
    KnowledgeDomain, Document, DocumentChunk, IngestionJob, ProcessingStatus
)
from app.schemas.knowledge_base import (
    KnowledgeDomain as KnowledgeDomainSchema,
    KnowledgeDomainCreate, KnowledgeDomainUpdate,
    DomainStats, SystemStats
)

logger = structlog.get_logger()
router = APIRouter()


@router.post("/domains", response_model=KnowledgeDomainSchema)
async def create_knowledge_domain(
    domain_data: KnowledgeDomainCreate,
    current_user: User = Depends(get_current_superuser),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new knowledge domain
    
    Only superusers can create new knowledge domains.
    """
    
    try:
        # Check if domain name already exists
        existing_query = select(KnowledgeDomain).where(KnowledgeDomain.name == domain_data.name)
        existing_result = await db.execute(existing_query)
        existing_domain = existing_result.scalar_one_or_none()
        
        if existing_domain:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Domain with name '{domain_data.name}' already exists"
            )
        
        # Create new domain
        domain = KnowledgeDomain(**domain_data.model_dump())
        db.add(domain)
        await db.commit()
        await db.refresh(domain)
        
        logger.info(
            "Knowledge domain created",
            domain_id=domain.id,
            domain_name=domain.name,
            created_by=current_user.id
        )
        
        return domain
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Failed to create knowledge domain", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create knowledge domain"
        )


@router.get("/domains", response_model=List[KnowledgeDomainSchema])
async def list_knowledge_domains(
    active_only: bool = Query(default=True, description="Only return active domains"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List knowledge domains accessible to the current user
    """
    
    try:
        query = select(KnowledgeDomain)
        
        # Filter by active status if requested
        if active_only:
            query = query.where(KnowledgeDomain.is_active == True)
        
        # For non-superusers, filter by allowed domains
        if not current_user.is_superuser and current_user.allowed_domains:
            try:
                allowed_domains = json.loads(current_user.allowed_domains)
                query = query.where(KnowledgeDomain.name.in_(allowed_domains))
            except json.JSONDecodeError:
                logger.warning("Invalid allowed_domains JSON for user", user_id=current_user.id)
                # Return empty list if JSON is invalid
                return []
        
        query = query.order_by(KnowledgeDomain.name)
        result = await db.execute(query)
        domains = result.scalars().all()
        
        return domains
        
    except Exception as e:
        logger.error("Failed to list knowledge domains", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve knowledge domains"
        )


@router.get("/domains/{domain_id}", response_model=KnowledgeDomainSchema)
async def get_knowledge_domain(
    domain_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get detailed information about a specific knowledge domain
    """
    
    try:
        result = await db.execute(select(KnowledgeDomain).where(KnowledgeDomain.id == domain_id))
        domain = result.scalar_one_or_none()
        
        if not domain:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Knowledge domain not found"
            )
        
        # Check access permissions
        if not current_user.is_superuser and current_user.allowed_domains:
            try:
                allowed_domains = json.loads(current_user.allowed_domains)
                if domain.name not in allowed_domains:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access denied to this knowledge domain"
                    )
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this knowledge domain"
                )
        
        return domain
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get knowledge domain", domain_id=domain_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve knowledge domain"
        )


@router.put("/domains/{domain_id}", response_model=KnowledgeDomainSchema)
async def update_knowledge_domain(
    domain_id: UUID,
    domain_update: KnowledgeDomainUpdate,
    current_user: User = Depends(get_current_superuser),
    db: AsyncSession = Depends(get_db)
):
    """
    Update a knowledge domain
    
    Only superusers can update knowledge domains.
    """
    
    try:
        result = await db.execute(select(KnowledgeDomain).where(KnowledgeDomain.id == domain_id))
        domain = result.scalar_one_or_none()
        
        if not domain:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Knowledge domain not found"
            )
        
        # Update fields
        update_data = domain_update.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(domain, field, value)
        
        await db.commit()
        await db.refresh(domain)
        
        logger.info(
            "Knowledge domain updated",
            domain_id=domain.id,
            domain_name=domain.name,
            updated_by=current_user.id
        )
        
        return domain
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Failed to update knowledge domain", domain_id=domain_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update knowledge domain"
        )


@router.delete("/domains/{domain_id}")
async def delete_knowledge_domain(
    domain_id: UUID,
    force: bool = Query(default=False, description="Force delete even if domain has documents"),
    current_user: User = Depends(get_current_superuser),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a knowledge domain
    
    Only superusers can delete knowledge domains.
    If force=False and domain has documents, deletion will be rejected.
    """
    
    try:
        result = await db.execute(select(KnowledgeDomain).where(KnowledgeDomain.id == domain_id))
        domain = result.scalar_one_or_none()
        
        if not domain:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Knowledge domain not found"
            )
        
        # Check if domain has documents
        doc_count_query = select(func.count(Document.id)).where(Document.domain_id == domain_id)
        doc_count_result = await db.execute(doc_count_query)
        doc_count = doc_count_result.scalar()
        
        if doc_count > 0 and not force:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot delete domain with {doc_count} documents. Use force=true to override."
            )
        
        # Delete the domain (will cascade to documents and chunks if force=true)
        await db.delete(domain)
        await db.commit()
        
        logger.info(
            "Knowledge domain deleted",
            domain_id=domain_id,
            domain_name=domain.name,
            document_count=doc_count,
            force_delete=force,
            deleted_by=current_user.id
        )
        
        return {"message": f"Knowledge domain '{domain.name}' deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Failed to delete knowledge domain", domain_id=domain_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete knowledge domain"
        )


@router.get("/domains/{domain_id}/stats", response_model=DomainStats)
async def get_domain_stats(
    domain_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get statistics for a specific knowledge domain
    """
    
    try:
        # Check domain access
        result = await db.execute(select(KnowledgeDomain).where(KnowledgeDomain.id == domain_id))
        domain = result.scalar_one_or_none()
        
        if not domain:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Knowledge domain not found"
            )
        
        # Check access permissions
        if not current_user.is_superuser and current_user.allowed_domains:
            try:
                allowed_domains = json.loads(current_user.allowed_domains)
                if domain.name not in allowed_domains:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access denied to this knowledge domain"
                    )
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this knowledge domain"
                )
        
        # Calculate statistics
        stats_query = select(
            func.count(Document.id).label('total_documents'),
            func.sum(Document.file_size).label('total_size_bytes'),
            func.count().filter(Document.status == ProcessingStatus.COMPLETED).label('active_documents'),
            func.count().filter(Document.status == ProcessingStatus.FAILED).label('failed_documents'),
            func.max(Document.processed_at).label('last_ingestion')
        ).where(Document.domain_id == domain_id)
        
        stats_result = await db.execute(stats_query)
        stats = stats_result.first()
        
        # Get chunk count
        chunk_count_query = select(func.count(DocumentChunk.id)).where(
            DocumentChunk.domain_id == domain_id
        )
        chunk_count_result = await db.execute(chunk_count_query)
        chunk_count = chunk_count_result.scalar()
        
        return DomainStats(
            domain_id=domain_id,
            domain_name=domain.name,
            total_documents=stats.total_documents or 0,
            total_chunks=chunk_count or 0,
            total_size_bytes=stats.total_size_bytes or 0,
            active_documents=stats.active_documents or 0,
            failed_documents=stats.failed_documents or 0,
            last_ingestion=stats.last_ingestion
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get domain stats", domain_id=domain_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve domain statistics"
        )


@router.get("/stats", response_model=SystemStats)
async def get_system_stats(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get overall system statistics
    
    Returns aggregated statistics across all accessible domains.
    """
    
    try:
        # Build domain filter for non-superusers
        domain_filter = None
        if not current_user.is_superuser and current_user.allowed_domains:
            try:
                allowed_domains = json.loads(current_user.allowed_domains)
                domain_filter = KnowledgeDomain.name.in_(allowed_domains)
            except json.JSONDecodeError:
                # Return empty stats if JSON is invalid
                return SystemStats(
                    total_domains=0,
                    total_documents=0,
                    total_chunks=0,
                    total_size_bytes=0,
                    active_ingestion_jobs=0,
                    domains=[]
                )
        
        # Get domain statistics
        domain_stats_query = select(
            KnowledgeDomain.id,
            KnowledgeDomain.name,
            func.count(Document.id).label('total_documents'),
            func.sum(Document.file_size).label('total_size_bytes'),
            func.count().filter(Document.status == ProcessingStatus.COMPLETED).label('active_documents'),
            func.count().filter(Document.status == ProcessingStatus.FAILED).label('failed_documents'),
            func.max(Document.processed_at).label('last_ingestion')
        ).select_from(
            KnowledgeDomain
        ).outerjoin(
            Document, Document.domain_id == KnowledgeDomain.id
        ).group_by(
            KnowledgeDomain.id, KnowledgeDomain.name
        )
        
        if domain_filter is not None:
            domain_stats_query = domain_stats_query.where(domain_filter)
        
        domain_stats_result = await db.execute(domain_stats_query)
        domain_stats_rows = domain_stats_result.fetchall()
        
        # Get chunk counts for each domain
        chunk_counts = {}
        for domain_row in domain_stats_rows:
            chunk_count_query = select(func.count(DocumentChunk.id)).where(
                DocumentChunk.domain_id == domain_row.id
            )
            chunk_count_result = await db.execute(chunk_count_query)
            chunk_counts[domain_row.id] = chunk_count_result.scalar() or 0
        
        # Build domain stats list
        domains = []
        for row in domain_stats_rows:
            domains.append(DomainStats(
                domain_id=row.id,
                domain_name=row.name,
                total_documents=row.total_documents or 0,
                total_chunks=chunk_counts.get(row.id, 0),
                total_size_bytes=row.total_size_bytes or 0,
                active_documents=row.active_documents or 0,
                failed_documents=row.failed_documents or 0,
                last_ingestion=row.last_ingestion
            ))
        
        # Calculate totals
        total_documents = sum(d.total_documents for d in domains)
        total_chunks = sum(d.total_chunks for d in domains)
        total_size_bytes = sum(d.total_size_bytes for d in domains)
        
        # Get active ingestion jobs count
        active_jobs_query = select(func.count(IngestionJob.id)).where(
            IngestionJob.status.in_([ProcessingStatus.PENDING, ProcessingStatus.PROCESSING])
        )
        
        if domain_filter is not None:
            # Join with domains to apply filter
            active_jobs_query = active_jobs_query.select_from(
                IngestionJob
            ).join(
                KnowledgeDomain, IngestionJob.domain_id == KnowledgeDomain.id
            ).where(domain_filter)
        
        active_jobs_result = await db.execute(active_jobs_query)
        active_ingestion_jobs = active_jobs_result.scalar() or 0
        
        return SystemStats(
            total_domains=len(domains),
            total_documents=total_documents,
            total_chunks=total_chunks,
            total_size_bytes=total_size_bytes,
            active_ingestion_jobs=active_ingestion_jobs,
            domains=domains
        )
        
    except Exception as e:
        logger.error("Failed to get system stats", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve system statistics"
        ) 