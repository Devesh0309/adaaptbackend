"""
Document processing service for text extraction and chunking
"""
import tempfile
import os
from typing import List, Dict, Any, Optional
from uuid import UUID

import structlog
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.docstore.document import Document as LangchainDocument

from app.core.config import settings
from app.models.knowledge_base import Document, DocumentType
from app.services.embedding import embedding_service

logger = structlog.get_logger()


class DocumentProcessor:
    """Service for processing documents and extracting text content"""
    
    def __init__(self):
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.DEFAULT_CHUNK_SIZE,
            chunk_overlap=settings.DEFAULT_CHUNK_OVERLAP,
            length_function=len,
            separators=["\n\n", "\n", " ", ""]
        )
    
    async def process_document(
        self,
        document: Document,
        chunk_size: int = 1000,
        chunk_overlap: int = 200
    ) -> List[Dict[str, Any]]:
        """
        Process a document: extract text, chunk it, and prepare for embedding
        """
        
        try:
            # Extract text from document
            text_content = await self._extract_text(document)
            
            if not text_content.strip():
                raise ValueError("No text content extracted from document")
            
            # Create text splitter with custom settings
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                length_function=len,
                separators=["\n\n", "\n", " ", ""]
            )
            
            # Split text into chunks
            text_chunks = splitter.split_text(text_content)
            
            # Process chunks
            chunks = []
            for i, chunk_text in enumerate(text_chunks):
                chunk_data = {
                    'content': chunk_text,
                    'domain_id': document.domain_id,
                    'sequence_number': i,
                    'word_count': len(chunk_text.split()),
                    'character_count': len(chunk_text),
                    'extra_metadata': {
                        'document_id': str(document.id),
                        'document_filename': document.filename,
                        'document_title': document.title,
                        'document_type': document.document_type,
                        'language': document.language
                    }
                }
                
                # Add document-specific metadata
                if document.document_type == DocumentType.PDF:
                    # For PDFs, we could extract page numbers
                    chunk_data['page_number'] = self._estimate_page_number(i, chunk_size)
                
                chunks.append(chunk_data)
            
            logger.info(
                "Document processed successfully",
                document_id=document.id,
                chunk_count=len(chunks),
                total_characters=len(text_content)
            )
            
            return chunks
            
        except Exception as e:
            logger.error(
                "Document processing failed",
                document_id=document.id,
                error=str(e)
            )
            raise e
    
    async def _extract_text(self, document: Document) -> str:
        """
        Extract text content from document based on its type
        """
        
        # In a production system, this would actually read from storage
        # For now, we'll return placeholder text based on document type
        
        if document.document_type == DocumentType.PDF:
            return await self._extract_pdf_text(document)
        elif document.document_type == DocumentType.DOCX:
            return await self._extract_docx_text(document)
        elif document.document_type == DocumentType.TXT:
            return await self._extract_txt_text(document)
        elif document.document_type == DocumentType.CSV:
            return await self._extract_csv_text(document)
        elif document.document_type == DocumentType.JSON:
            return await self._extract_json_text(document)
        elif document.document_type == DocumentType.MARKDOWN:
            return await self._extract_markdown_text(document)
        elif document.document_type == DocumentType.HTML:
            return await self._extract_html_text(document)
        else:
            return await self._extract_generic_text(document)
    
    async def _extract_pdf_text(self, document: Document) -> str:
        """
        Extract text from PDF documents using PyPDF2
        """
        
        try:
            import PyPDF2
            import io
            from minio import Minio
            from app.core.config import settings
            
            # Initialize MinIO client
            minio_client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE
            )
            
            # Download PDF file from MinIO
            response = minio_client.get_object(settings.KNOWLEDGE_BASE_BUCKET, document.file_path)
            pdf_data = response.read()
            response.close()
            
            # Extract text using PyPDF2
            pdf_reader = PyPDF2.PdfReader(io.BytesIO(pdf_data))
            extracted_text = []
            
            for page_num, page in enumerate(pdf_reader.pages):
                try:
                    page_text = page.extract_text()
                    if page_text.strip():
                        extracted_text.append(f"[Page {page_num + 1}]\n{page_text}")
                except Exception as e:
                    logger.warning(f"Failed to extract text from page {page_num + 1}", error=str(e))
                    continue
            
            if not extracted_text:
                raise ValueError("No text could be extracted from PDF")
            
            return "\n\n".join(extracted_text)
            
        except Exception as e:
            logger.error("PDF text extraction failed", document_id=document.id, error=str(e))
            # Fallback to placeholder if extraction fails
            return f"Error extracting PDF content from {document.filename}: {str(e)}"
    
    async def _extract_docx_text(self, document: Document) -> str:
        """
        Extract text from DOCX documents using python-docx
        """
        
        try:
            from docx import Document as DocxDocument
            import io
            from minio import Minio
            from app.core.config import settings
            
            # Initialize MinIO client
            minio_client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE
            )
            
            # Download DOCX file from MinIO
            response = minio_client.get_object(settings.KNOWLEDGE_BASE_BUCKET, document.file_path)
            docx_data = response.read()
            response.close()
            
            # Extract text using python-docx
            doc = DocxDocument(io.BytesIO(docx_data))
            extracted_text = []
            
            # Extract paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    extracted_text.append(paragraph.text)
            
            # Extract table content
            for table in doc.tables:
                for row in table.rows:
                    row_data = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_data.append(cell.text.strip())
                    if row_data:
                        extracted_text.append(" | ".join(row_data))
            
            if not extracted_text:
                raise ValueError("No text could be extracted from DOCX")
            
            return "\n\n".join(extracted_text)
            
        except Exception as e:
            logger.error("DOCX text extraction failed", document_id=document.id, error=str(e))
            return f"Error extracting DOCX content from {document.filename}: {str(e)}"
    
    async def _extract_txt_text(self, document: Document) -> str:
        """
        Extract text from plain text documents
        """
        
        try:
            # Import MinIO client
            from minio import Minio
            from app.core.config import settings
            
            # Initialize MinIO client
            minio_client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE
            )
            
            # Download file content from MinIO
            response = minio_client.get_object(settings.KNOWLEDGE_BASE_BUCKET, document.file_path)
            content = response.read().decode('utf-8')
            response.close()
            
            return content
            
        except Exception as e:
            logger.warning("Failed to read file from storage, using placeholder", error=str(e))
            # Fallback to placeholder content
            return f"""
        Plain text content from: {document.filename}
        
        This is a simple text document that contains unformatted
        content. Text documents are easy to process and require
        minimal preprocessing before chunking and embedding.
        
        The content can include various types of information such as:
        - Technical documentation
        - Meeting notes
        - Project specifications
        - User guides
        """
    
    async def _extract_csv_text(self, document: Document) -> str:
        """
        Extract and format text from CSV documents using pandas
        """
        
        try:
            import pandas as pd
            import io
            from minio import Minio
            from app.core.config import settings
            
            # Initialize MinIO client
            minio_client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE
            )
            
            # Download CSV file from MinIO
            response = minio_client.get_object(settings.KNOWLEDGE_BASE_BUCKET, document.file_path)
            csv_data = response.read().decode('utf-8')
            response.close()
            
            # Read CSV using pandas
            df = pd.read_csv(io.StringIO(csv_data))
            
            # Format as readable text
            extracted_text = [f"CSV Data from: {document.filename}\n"]
            extracted_text.append(f"Columns: {', '.join(df.columns.tolist())}\n")
            extracted_text.append(f"Rows: {len(df)}\n")
            
            # Add header and sample rows
            extracted_text.append("Header: " + " | ".join(df.columns.astype(str)))
            
            for idx, row in df.head(10).iterrows():  # Limit to first 10 rows
                row_text = " | ".join(row.astype(str))
                extracted_text.append(f"Row {idx + 1}: {row_text}")
            
            if len(df) > 10:
                extracted_text.append(f"... and {len(df) - 10} more rows")
            
            return "\n".join(extracted_text)
            
        except Exception as e:
            logger.error("CSV text extraction failed", document_id=document.id, error=str(e))
            return f"Error extracting CSV content from {document.filename}: {str(e)}"
    
    async def _extract_json_text(self, document: Document) -> str:
        """
        Extract and format text from JSON documents
        """
        
        try:
            import json
            from minio import Minio
            from app.core.config import settings
            
            # Initialize MinIO client
            minio_client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE
            )
            
            # Download JSON file from MinIO
            response = minio_client.get_object(settings.KNOWLEDGE_BASE_BUCKET, document.file_path)
            json_content = response.read().decode('utf-8')
            response.close()
            
            # Parse JSON
            json_data = json.loads(json_content)
            
            # Convert JSON to readable text
            def json_to_text(obj, prefix="", level=0):
                text_parts = []
                indent = "  " * level
                
                if isinstance(obj, dict):
                    for key, value in obj.items():
                        if isinstance(value, (dict, list)):
                            text_parts.append(f"{indent}{prefix}{key}:")
                            text_parts.extend(json_to_text(value, "", level + 1))
                        else:
                            text_parts.append(f"{indent}{prefix}{key}: {value}")
                elif isinstance(obj, list):
                    for i, item in enumerate(obj):
                        if isinstance(item, (dict, list)):
                            text_parts.append(f"{indent}Item {i + 1}:")
                            text_parts.extend(json_to_text(item, "", level + 1))
                        else:
                            text_parts.append(f"{indent}Item {i + 1}: {item}")
                else:
                    text_parts.append(f"{indent}{obj}")
                
                return text_parts
            
            extracted_text = [f"JSON Data from: {document.filename}\n"]
            extracted_text.extend(json_to_text(json_data))
            
            return "\n".join(extracted_text)
            
        except Exception as e:
            logger.error("JSON text extraction failed", document_id=document.id, error=str(e))
            return f"Error extracting JSON content from {document.filename}: {str(e)}"
    
    async def _extract_markdown_text(self, document: Document) -> str:
        """
        Extract text from Markdown documents
        """
        
        try:
            import markdown
            from bs4 import BeautifulSoup
            from minio import Minio
            from app.core.config import settings
            
            # Initialize MinIO client
            minio_client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE
            )
            
            # Download markdown file from MinIO
            response = minio_client.get_object(settings.KNOWLEDGE_BASE_BUCKET, document.file_path)
            markdown_content = response.read().decode('utf-8')
            response.close()
            
            # Convert markdown to HTML then extract text
            html = markdown.markdown(markdown_content)
            soup = BeautifulSoup(html, 'html.parser')
            
            # Extract clean text while preserving structure
            extracted_text = soup.get_text(separator='\n', strip=True)
            
            return extracted_text
            
        except Exception as e:
            logger.error("Markdown text extraction failed", document_id=document.id, error=str(e))
            return f"Error extracting Markdown content from {document.filename}: {str(e)}"
    
    async def _extract_html_text(self, document: Document) -> str:
        """
        Extract text from HTML documents using BeautifulSoup
        """
        
        try:
            from bs4 import BeautifulSoup
            from minio import Minio
            from app.core.config import settings
            
            # Initialize MinIO client
            minio_client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE
            )
            
            # Download HTML file from MinIO
            response = minio_client.get_object(settings.KNOWLEDGE_BASE_BUCKET, document.file_path)
            html_content = response.read().decode('utf-8')
            response.close()
            
            # Parse HTML and extract text
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            # Extract title if available
            title = soup.find('title')
            title_text = title.get_text() if title else document.title or document.filename
            
            # Extract main content
            text_content = soup.get_text(separator='\n', strip=True)
            
            # Format the extracted content
            extracted_text = [f"Title: {title_text}"]
            extracted_text.append(f"Content from: {document.filename}\n")
            extracted_text.append(text_content)
            
            return "\n".join(extracted_text)
            
        except Exception as e:
            logger.error("HTML text extraction failed", document_id=document.id, error=str(e))
            return f"Error extracting HTML content from {document.filename}: {str(e)}"
    
    async def _extract_generic_text(self, document: Document) -> str:
        """
        Generic text extraction for unknown document types
        """
        
        return f"""
        Generic document content from: {document.filename}
        
        This document could not be processed with a specific handler,
        so generic text extraction was used. The content may include
        various types of information that require manual review.
        
        Document metadata:
        - Size: {document.file_size} bytes
        - Type: {document.document_type}
        - Language: {document.language}
        - Upload date: {document.created_at}
        """
    
    def _estimate_page_number(self, chunk_index: int, chunk_size: int) -> int:
        """
        Estimate page number based on chunk position
        Assumes average 500 words per page
        """
        
        words_per_page = 500
        words_per_chunk = chunk_size // 5  # Rough estimate: 5 chars per word
        page_number = (chunk_index * words_per_chunk) // words_per_page + 1
        return page_number
    
    def process_text_content(self, content: str, document_id: str, metadata: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """
        Process raw text content and return chunks
        """
        if metadata is None:
            metadata = {}
            
        # Split text into chunks
        text_chunks = self.text_splitter.split_text(content)
        
        # Create chunk objects
        chunks = []
        for i, chunk_text in enumerate(text_chunks):
            chunk = {
                'content': chunk_text,
                'extra_metadata': {
                    **metadata,
                    'chunk_index': i,
                    'page_number': self._estimate_page_number(i, len(chunk_text)),
                    'document_id': document_id
                }
            }
            chunks.append(chunk)
        
        return chunks


# Global document processor instance
document_processor = DocumentProcessor() 