"""
Embedding service for vector generation and ChromaDB management
"""
import uuid
from typing import List, Dict, Any, Optional
import structlog
import chromadb
from sentence_transformers import SentenceTransformer
import numpy as np

from app.core.config import settings

logger = structlog.get_logger()

class EmbeddingService:
    """Service for generating embeddings and managing vector storage"""
    
    def __init__(self):
        self.model = None
        self.chroma_client = None
        self._initialize()
    
    def _initialize(self):
        """Initialize embedding model and ChromaDB client"""
        try:
            # Initialize sentence transformer
            self.model = SentenceTransformer(settings.EMBEDDING_MODEL)
            logger.info("Embedding model loaded", model=settings.EMBEDDING_MODEL)
            
            # Initialize ChromaDB client
            self.chroma_client = chromadb.PersistentClient(
                path=settings.CHROMA_PERSIST_DIRECTORY
            )
            logger.info("ChromaDB client initialized", path=settings.CHROMA_PERSIST_DIRECTORY)
            
        except Exception as e:
            logger.error("Failed to initialize embedding service", error=str(e))
            raise e
    
    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for a list of texts"""
        try:
            if not texts:
                return []
            
            embeddings = self.model.encode(texts)
            # Convert to list of lists for ChromaDB compatibility
            return embeddings.tolist()
            
        except Exception as e:
            logger.error("Failed to generate embeddings", error=str(e))
            raise e
    
    def get_or_create_collection(self, domain_id: str) -> chromadb.Collection:
        """Get or create a ChromaDB collection for a domain"""
        try:
            collection_name = f"domain_{domain_id}"
            
            # Try to get existing collection
            try:
                collection = self.chroma_client.get_collection(collection_name)
                logger.info("Using existing collection", name=collection_name)
            except:
                # Create new collection if it doesn't exist
                collection = self.chroma_client.create_collection(
                    name=collection_name,
                    metadata={"domain_id": domain_id}
                )
                logger.info("Created new collection", name=collection_name)
            
            return collection
            
        except Exception as e:
            logger.error("Failed to get/create collection", error=str(e))
            raise e
    
    def store_document_chunks(
        self, 
        domain_id: str, 
        document_id: str, 
        chunks: List[Dict[str, Any]]
    ) -> bool:
        """Store document chunks as embeddings in ChromaDB"""
        try:
            collection = self.get_or_create_collection(domain_id)
            
            # Prepare data for ChromaDB
            texts = []
            metadatas = []
            ids = []
            
            for i, chunk in enumerate(chunks):
                chunk_id = f"{document_id}_chunk_{i}"
                texts.append(chunk['content'])
                
                metadata = {
                    'document_id': document_id,
                    'chunk_sequence': i,
                    'domain_id': domain_id,
                    **chunk.get('extra_metadata', {})
                }
                metadatas.append(metadata)
                ids.append(chunk_id)
            
            # Generate embeddings
            embeddings = self.generate_embeddings(texts)
            
            # Store in ChromaDB
            collection.add(
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas,
                ids=ids
            )
            
            logger.info(
                "Stored document chunks", 
                document_id=document_id,
                chunk_count=len(chunks),
                domain_id=domain_id
            )
            
            return True
            
        except Exception as e:
            logger.error("Failed to store document chunks", error=str(e))
            return False
    
    def search_similar_chunks(
        self, 
        query: str, 
        domain_ids: List[str], 
        limit: int = 10,
        similarity_threshold: float = 0.7,
        allowed_domain_ids: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar chunks across authorized domains using vector similarity.
        
        This method only searches collections for the provided domain_ids list,
        preventing access to unauthorized domain collections by iterating only
        through the allowed domain_ids and skipping any domains not in the user's
        accessible list.
        
        Args:
            query: The search query text
            domain_ids: List of authorized domain IDs to search within
            limit: Maximum number of results to return
            similarity_threshold: Minimum similarity score threshold
            allowed_domain_ids: Optional list of allowed domain IDs for validation
            
        Returns:
            List of search results sorted by similarity score
            
        Raises:
            ValueError: If unauthorized domains are requested
        """
        try:
            # Validate input parameters
            if not query or not query.strip():
                logger.warning("Empty query provided to search_similar_chunks")
                return []
            
            if not domain_ids:
                logger.warning("No domain IDs provided to search_similar_chunks")
                return []
            
            # Validate domain_ids are strings (UUID format expected)
            validated_domain_ids = []
            for domain_id in domain_ids:
                if not isinstance(domain_id, str) or not domain_id.strip():
                    logger.warning("Invalid domain ID format", domain_id=domain_id)
                    continue
                validated_domain_ids.append(domain_id.strip())
            
            if not validated_domain_ids:
                logger.warning("No valid domain IDs after validation")
                return []
            
            # Domain access validation: validate that all requested domain_ids are in the allowed list
            if allowed_domain_ids is not None:
                allowed_set = set(allowed_domain_ids)
                requested_set = set(validated_domain_ids)
                
                # Check if all requested domains are in the allowed list
                unauthorized_domains = requested_set - allowed_set
                if unauthorized_domains:
                    logger.error(
                        "Access denied: unauthorized domains requested in vector search",
                        unauthorized_domains=list(unauthorized_domains),
                        allowed_domains=allowed_domain_ids,
                        requested_domains=validated_domain_ids
                    )
                    raise ValueError(
                        f"Access denied to domains: {list(unauthorized_domains)}. "
                        f"Only domains {allowed_domain_ids} are authorized for this search."
                    )
                
                logger.info(
                    "Domain access validation passed",
                    requested_domains=validated_domain_ids,
                    allowed_domains=allowed_domain_ids
                )
            
            logger.info(
                "Starting vector search across authorized domains",
                query_length=len(query),
                domain_count=len(validated_domain_ids),
                limit=limit,
                similarity_threshold=similarity_threshold
            )
            
            # Generate embedding for query
            query_embedding = self.generate_embeddings([query])[0]
            
            all_results = []
            searched_domains = []
            failed_domains = []
            
            # Only search collections for the provided domain_ids list
            for domain_id in validated_domain_ids:
                try:
                    # Get collection for this specific authorized domain
                    collection = self.get_or_create_collection(domain_id)
                    collection_count = collection.count()
                    
                    if collection_count == 0:
                        logger.info("Empty collection for domain", domain_id=domain_id)
                        searched_domains.append(domain_id)
                        continue
                    
                    # Search in this domain's collection only
                    # Use a higher n_results per domain to get better overall results
                    per_domain_limit = min(limit * 2, 50)  # Get more results per domain for better aggregation
                    
                    results = collection.query(
                        query_embeddings=[query_embedding],
                        n_results=per_domain_limit,
                        include=['documents', 'metadatas', 'distances']
                    )
                    
                    # Process results - check if results exist
                    if results['documents'] and results['documents'][0]:
                        domain_results_count = 0
                        for i in range(len(results['documents'][0])):
                            distance = results['distances'][0][i]
                            similarity_score = 1 - distance  # Convert distance to similarity
                            
                            # Apply similarity threshold filtering
                            # ChromaDB cosine distance: lower distance = higher similarity
                            # Convert threshold to distance: distance = 1 - similarity_threshold
                            distance_threshold = 1 - similarity_threshold
                            
                            if distance <= distance_threshold:
                                result = {
                                    'content': results['documents'][0][i],
                                    'metadata': results['metadatas'][0][i],
                                    'similarity_score': similarity_score,
                                    'domain_id': domain_id,
                                }
                                all_results.append(result)
                                domain_results_count += 1
                        
                        logger.debug(
                            "Domain search completed",
                            domain_id=domain_id,
                            collection_size=collection_count,
                            results_found=domain_results_count,
                            total_candidates=len(results['documents'][0])
                        )
                    else:
                        logger.debug("No documents found in search results", domain_id=domain_id)
                    
                    searched_domains.append(domain_id)
                            
                except Exception as e:
                    logger.warning(
                        "Failed to search domain collection", 
                        domain_id=domain_id, 
                        error=str(e)
                    )
                    failed_domains.append(domain_id)
                    continue
            
            # Sort all results by similarity score (highest first)
            all_results.sort(key=lambda x: x['similarity_score'], reverse=True)
            
            # Return top results up to the limit
            final_results = all_results[:limit]
            
            logger.info(
                "Vector search completed",
                query=query[:100] + "..." if len(query) > 100 else query,
                domains_searched=len(searched_domains),
                domains_failed=len(failed_domains),
                total_candidates=len(all_results),
                final_results=len(final_results),
                avg_similarity=sum(r['similarity_score'] for r in final_results) / len(final_results) if final_results else 0
            )
            
            return final_results
            
        except Exception as e:
            logger.error("Failed to search similar chunks", error=str(e))
            return []
    
    def get_collection_stats(self, domain_id: str) -> Dict[str, Any]:
        """Get statistics for a domain's collection"""
        try:
            collection = self.get_or_create_collection(domain_id)
            count = collection.count()
            
            return {
                'domain_id': domain_id,
                'chunk_count': count,
                'collection_name': f"domain_{domain_id}"
            }
            
        except Exception as e:
            logger.error("Failed to get collection stats", error=str(e))
            return {'domain_id': domain_id, 'chunk_count': 0, 'error': str(e)}


# Global embedding service instance
embedding_service = EmbeddingService()


