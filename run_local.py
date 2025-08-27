#!/usr/bin/env python3
"""
Local development runner for Adaapt AI Knowledge Base System
"""
import sys
import os
from pathlib import Path

# Add the project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

if __name__ == "__main__":
    import uvicorn
    
    # Import the app after setting up the path
    from app.main import app
    
    print("🚀 Starting Adaapt AI Knowledge Base System")
    print("📝 API Documentation: http://localhost:8000/docs")
    print("🔧 Interactive API: http://localhost:8000/redoc")
    print("❤️  Health Check: http://localhost:8000/health")
    print("-" * 50)
    
    # Run the server
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    ) 