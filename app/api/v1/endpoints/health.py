"""
Health check endpoints for system monitoring
"""
import asyncio
import time
from typing import Dict, Any

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.core.config import settings
from app.core.database import get_db

logger = structlog.get_logger()
router = APIRouter()


@router.get("/health")
async def health_check():
    """
    Basic health check endpoint
    
    Returns simple OK status for load balancer health checks.
    """
    return {
        "status": "healthy",
        "service": "adaapt-ai-knowledge-base",
        "version": "1.0.0",
        "timestamp": int(time.time())
    }


@router.get("/health/detailed")
async def detailed_health_check(db: AsyncSession = Depends(get_db)):
    """
    Detailed health check with dependency verification
    
    Checks database connectivity and other critical services.
    """
    
    health_status = {
        "status": "healthy",
        "service": "adaapt-ai-knowledge-base",
        "version": "1.0.0",
        "timestamp": int(time.time()),
        "checks": {}
    }
    
    overall_healthy = True
    
    # Database health check
    try:
        start_time = time.time()
        result = await db.execute(text("SELECT 1"))
        db_response_time = (time.time() - start_time) * 1000
        
        health_status["checks"]["database"] = {
            "status": "healthy",
            "response_time_ms": round(db_response_time, 2),
            "details": "PostgreSQL connection successful"
        }
    except Exception as e:
        logger.error("Database health check failed", error=str(e))
        health_status["checks"]["database"] = {
            "status": "unhealthy",
            "error": str(e),
            "details": "Failed to connect to PostgreSQL"
        }
        overall_healthy = False
    
    # Vector database health check (ChromaDB)
    try:
        # This would check ChromaDB connectivity
        # For now, just a placeholder
        health_status["checks"]["vector_db"] = {
            "status": "healthy",
            "details": "ChromaDB connectivity (placeholder)"
        }
    except Exception as e:
        health_status["checks"]["vector_db"] = {
            "status": "unhealthy",
            "error": str(e),
            "details": "Failed to connect to ChromaDB"
        }
        overall_healthy = False
    
    # File storage health check (MinIO/S3)
    try:
        # This would check MinIO connectivity
        # For now, just a placeholder
        health_status["checks"]["file_storage"] = {
            "status": "healthy",
            "details": "MinIO connectivity (placeholder)"
        }
    except Exception as e:
        health_status["checks"]["file_storage"] = {
            "status": "unhealthy",
            "error": str(e),
            "details": "Failed to connect to MinIO"
        }
        overall_healthy = False
    
    # Memory usage check
    try:
        import psutil
        memory = psutil.virtual_memory()
        health_status["checks"]["memory"] = {
            "status": "healthy" if memory.percent < 90 else "warning",
            "usage_percent": memory.percent,
            "available_gb": round(memory.available / (1024**3), 2),
            "details": f"Memory usage at {memory.percent}%"
        }
        
        if memory.percent > 95:
            overall_healthy = False
            
    except ImportError:
        health_status["checks"]["memory"] = {
            "status": "unknown",
            "details": "psutil not available for memory monitoring"
        }
    except Exception as e:
        health_status["checks"]["memory"] = {
            "status": "error",
            "error": str(e)
        }
    
    # Disk usage check
    try:
        import psutil
        disk = psutil.disk_usage('/')
        disk_percent = (disk.used / disk.total) * 100
        
        health_status["checks"]["disk"] = {
            "status": "healthy" if disk_percent < 90 else "warning",
            "usage_percent": round(disk_percent, 2),
            "free_gb": round(disk.free / (1024**3), 2),
            "details": f"Disk usage at {disk_percent:.1f}%"
        }
        
        if disk_percent > 95:
            overall_healthy = False
            
    except ImportError:
        health_status["checks"]["disk"] = {
            "status": "unknown",
            "details": "psutil not available for disk monitoring"
        }
    except Exception as e:
        health_status["checks"]["disk"] = {
            "status": "error",
            "error": str(e)
        }
    
    # Update overall status
    if not overall_healthy:
        health_status["status"] = "unhealthy"
        
    # Return appropriate HTTP status
    if overall_healthy:
        return health_status
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=health_status
        )


@router.get("/health/liveness")
async def liveness_probe():
    """
    Kubernetes liveness probe endpoint
    
    Simple check to determine if the application is running.
    """
    return {"status": "alive", "timestamp": int(time.time())}


@router.get("/health/readiness")
async def readiness_probe(db: AsyncSession = Depends(get_db)):
    """
    Kubernetes readiness probe endpoint
    
    Checks if the application is ready to serve traffic.
    """
    
    try:
        # Quick database connectivity check
        await db.execute(text("SELECT 1"))
        
        return {
            "status": "ready",
            "timestamp": int(time.time()),
            "details": "Service ready to accept traffic"
        }
        
    except Exception as e:
        logger.error("Readiness check failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "not_ready",
                "error": str(e),
                "timestamp": int(time.time())
            }
        ) 