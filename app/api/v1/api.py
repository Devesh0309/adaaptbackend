"""
Main API router for version 1
"""
from fastapi import APIRouter

from app.api.v1.endpoints import auth, health, ingestion, knowledge_base, chat

api_router = APIRouter()

# Authentication endpoints
api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["authentication"]
)

# Health endpoints
api_router.include_router(
    health.router,
    prefix="/health",
    tags=["health"]
)

# Knowledge base domain management
api_router.include_router(
    knowledge_base.router,
    prefix="/knowledge-base",
    tags=["knowledge-base"]
)

# Document ingestion and management
api_router.include_router(
    ingestion.router,
    prefix="/ingestion",
    tags=["ingestion"]
)

# AI Chat and Q&A endpoints
api_router.include_router(
    chat.router,
    prefix="/chat",
    tags=["ai-chat"]
) 