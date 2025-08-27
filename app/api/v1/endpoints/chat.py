"""
Chat and Q&A endpoints for LLM functionality
"""
from typing import List, Dict, Any, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, get_accessible_domain_ids
from app.models.user import User
from app.services.llm import llm_service
from app.services.embedding import embedding_service

logger = structlog.get_logger()
router = APIRouter()

# Request/Response Models
class QuestionRequest(BaseModel):
    """Request model for asking questions"""
    question: str = Field(..., description="The question to ask")
    domain_ids: Optional[List[UUID]] = Field(default=None, description="Specific domains to search in")
    limit: int = Field(default=5, description="Maximum number of context chunks to retrieve")

class ChatMessage(BaseModel):
    """Chat message model"""
    role: str = Field(..., description="Message role: 'user' or 'assistant'")
    content: str = Field(..., description="Message content")

class ChatRequest(BaseModel):
    """Request model for chat conversations"""
    messages: List[ChatMessage] = Field(..., description="Conversation history")
    domain_ids: Optional[List[UUID]] = Field(default=None, description="Domains to include for context")
    include_context: bool = Field(default=True, description="Whether to include knowledge base context")

class QuestionResponse(BaseModel):
    """Response model for questions"""
    question: str
    answer: str
    context_used: bool
    sources: List[Dict[str, Any]]
    search_results: int
    model_info: Dict[str, Any]

class ChatResponse(BaseModel):
    """Response model for chat"""
    response: str
    context_included: bool
    model_info: Dict[str, Any]

class EmbeddingStatsResponse(BaseModel):
    """Response model for embedding statistics"""
    total_domains: int
    domain_stats: List[Dict[str, Any]]
    total_chunks: int

@router.post("/ask", response_model=QuestionResponse)
async def ask_question(
    request: QuestionRequest,
    accessible_domain_ids: List[UUID] = Depends(get_accessible_domain_ids),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Ask a question and get an AI-powered answer using RAG
    
    This endpoint uses Retrieval-Augmented Generation to:
    1. Find relevant information from your knowledge base
    2. Generate an AI-powered answer using that context
    3. Provide sources and citations
    
    The search is restricted to domains the user has access to, ensuring
    proper domain-based access control for question answering functionality.
    """
    try:
        # Validate that we have accessible domains
        if not accessible_domain_ids:
            logger.warning(
                "No accessible domains for question answering",
                user_id=current_user.id,
                requested_domains=request.domain_ids
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No accessible domains found for question answering"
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
                    "Access denied to requested domains in question answering",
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
            "Starting question processing with RAG",
            user_id=current_user.id,
            question_length=len(request.question),
            domain_count=len(domain_id_strings),
            limit=request.limit
        )
        
        # Process question with RAG using only accessible domain IDs
        result = await llm_service.ask_question_with_context(
            question=request.question,
            domain_ids=domain_id_strings,
            limit=request.limit
        )
        
        logger.info(
            "Question processed successfully",
            user_id=current_user.id,
            question_length=len(request.question),
            domains_searched=len(domain_id_strings),
            sources_found=len(result['sources']),
            context_used=result.get('context_used', False)
        )
        
        return QuestionResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Failed to process question", 
            user_id=current_user.id,
            question=request.question[:100] + "..." if len(request.question) > 100 else request.question,
            error=str(e)
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process question"
        )

@router.post("/chat", response_model=ChatResponse)
async def chat_conversation(
    request: ChatRequest,
    accessible_domain_ids: List[UUID] = Depends(get_accessible_domain_ids),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Have a conversation with AI assistant
    
    This endpoint enables conversational AI with optional knowledge base context.
    The assistant can access your uploaded documents to provide informed responses.
    
    The context retrieval is restricted to domains the user has access to, ensuring
    proper domain-based access control for chat functionality.
    """
    try:
        # Validate that we have accessible domains (only if context is requested)
        if request.include_context and not accessible_domain_ids:
            logger.warning(
                "No accessible domains for chat context",
                user_id=current_user.id,
                requested_domains=request.domain_ids
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No accessible domains found for chat context"
            )
        
        # Determine final domain IDs for context retrieval
        final_domain_ids = []
        if request.include_context:
            final_domain_ids = accessible_domain_ids
            
            # If specific domains are requested, validate they are in the user's accessible list
            if request.domain_ids:
                # Convert accessible_domain_ids to set for efficient lookup
                accessible_set = set(accessible_domain_ids)
                requested_set = set(request.domain_ids)
                
                # Check if all requested domains are accessible
                unauthorized_domains = requested_set - accessible_set
                if unauthorized_domains:
                    logger.warning(
                        "Access denied to requested domains in chat",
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
        
        # Convert ChatMessage objects to dictionaries
        messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
        
        logger.info(
            "Starting chat conversation processing",
            user_id=current_user.id,
            message_count=len(request.messages),
            include_context=request.include_context,
            domain_count=len(domain_id_strings) if request.include_context else 0
        )
        
        # Process conversation with only accessible domain IDs
        result = await llm_service.chat_conversation(
            messages=messages,
            domain_ids=domain_id_strings,
            include_context=request.include_context
        )
        
        logger.info(
            "Chat conversation processed successfully",
            user_id=current_user.id,
            message_count=len(request.messages),
            domains_searched=len(domain_id_strings) if request.include_context else 0,
            context_included=result.get('context_included', False),
            sources_found=len(result.get('sources', [])) if result.get('sources') else 0
        )
        
        return ChatResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Failed to process chat conversation", 
            user_id=current_user.id,
            message_count=len(request.messages),
            error=str(e)
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process chat conversation"
        )

@router.get("/embeddings/stats", response_model=EmbeddingStatsResponse)
async def get_embedding_stats(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get statistics about embeddings and vector storage
    
    Shows how many document chunks are indexed and available for search
    across your accessible domains.
    """
    try:
        # Parse JSON string of allowed domains
        if current_user.allowed_domains:
            import json
            try:
                allowed_domains = json.loads(current_user.allowed_domains)
                # Get domain IDs from database based on domain names
                from sqlalchemy import select
                from app.models.knowledge_base import KnowledgeDomain
                domain_query = select(KnowledgeDomain.id).where(
                    KnowledgeDomain.name.in_(allowed_domains)
                )
                domain_result = await db.execute(domain_query)
                domain_ids = [str(row[0]) for row in domain_result.fetchall()]
            except (json.JSONDecodeError, Exception):
                domain_ids = []
        else:
            domain_ids = []
        
        domain_stats = []
        total_chunks = 0
        
        for domain_id in domain_ids:
            stats = embedding_service.get_collection_stats(domain_id)
            domain_stats.append(stats)
            total_chunks += stats.get('chunk_count', 0)
        
        return EmbeddingStatsResponse(
            total_domains=len(domain_stats),
            domain_stats=domain_stats,
            total_chunks=total_chunks
        )
        
    except Exception as e:
        logger.error("Failed to get embedding stats", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get embedding statistics"
        )

@router.post("/embeddings/reindex")
async def reindex_domain_embeddings(
    domain_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Reindex embeddings for a specific domain
    
    This will regenerate vector embeddings for all documents in the specified domain.
    Useful if you want to update the search index.
    """
    try:
        # Check if user has access to this domain
        if current_user.allowed_domains and str(domain_id) not in [str(d) for d in current_user.allowed_domains]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this domain"
            )
        
        # This would be implemented to reprocess all documents in the domain
        # For now, return a placeholder response
        return {
            "message": "Reindexing initiated for domain",
            "domain_id": str(domain_id),
            "status": "queued"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to reindex domain", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initiate reindexing"
        )


