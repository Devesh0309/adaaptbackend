"""
LLM service for chat, Q&A, and RAG functionality with OpenRouter support
"""
import os
from typing import List, Dict, Any, Optional
import structlog
import openai
from openai import AsyncOpenAI

from app.core.config import settings
from app.services.embedding import embedding_service

logger = structlog.get_logger()

class LLMService:
    """Service for LLM interactions and RAG functionality"""
    
    def __init__(self):
        self.openai_client = None
        self.openrouter_client = None
        self._initialize()
    
    def _initialize(self):
        """Initialize LLM clients (OpenAI and OpenRouter)"""
        try:
            # Initialize OpenRouter client if API key is available
            openrouter_api_key = os.getenv('OPENROUTER_API_KEY')
            if openrouter_api_key:
                self.openrouter_client = AsyncOpenAI(
                    api_key=openrouter_api_key,
                    base_url="https://openrouter.ai/api/v1"
                )
                logger.info("OpenRouter client initialized")
            
            # Initialize OpenAI client if API key is available
            openai_api_key = os.getenv('OPENAI_API_KEY')
            if openai_api_key:
                self.openai_client = AsyncOpenAI(api_key=openai_api_key)
                logger.info("OpenAI client initialized")
            
            if not self.openrouter_client and not self.openai_client:
                logger.warning("No LLM API keys found. Set OPENROUTER_API_KEY or OPENAI_API_KEY environment variables")
                
        except Exception as e:
            logger.error("Failed to initialize LLM service", error=str(e))
    
    async def generate_response(
        self, 
        messages: List[Dict[str, str]], 
        model: str = "google/gemma-2-9b-it:free",
        temperature: float = 0.7,
        max_tokens: int = 1000,
        use_openrouter: bool = True
    ) -> Dict[str, Any]:
        """Generate response using OpenRouter (preferred) or OpenAI"""
        try:
            # Prefer OpenRouter if available and requested
            client = None
            if use_openrouter and self.openrouter_client:
                client = self.openrouter_client
                logger.debug("Using OpenRouter client")
            elif self.openai_client:
                client = self.openai_client
                # Use OpenAI model if using OpenAI client
                if use_openrouter:
                    model = "gpt-3.5-turbo"
                logger.debug("Using OpenAI client")
            
            if not client:
                # Fallback response if no LLM configured
                return {
                    'content': "I'm sorry, but the LLM service is not configured with an API key. Please set your OPENROUTER_API_KEY or OPENAI_API_KEY environment variable to enable AI responses.",
                    'model': 'fallback',
                    'usage': {'total_tokens': 0}
                }
            
            response = await client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            return {
                'content': response.choices[0].message.content,
                'model': response.model,
                'usage': {
                    'prompt_tokens': response.usage.prompt_tokens if response.usage else 0,
                    'completion_tokens': response.usage.completion_tokens if response.usage else 0,
                    'total_tokens': response.usage.total_tokens if response.usage else 0
                }
            }
            
        except Exception as e:
            logger.error("Failed to generate LLM response", error=str(e))
            return {
                'content': f"Error generating response: {str(e)}",
                'model': 'error',
                'usage': {'total_tokens': 0}
            }
    
    async def ask_question_with_context(
        self, 
        question: str, 
        domain_ids: List[str],
        user_context: Optional[Dict[str, Any]] = None,
        limit: int = 5
    ) -> Dict[str, Any]:
        """Ask a question using RAG (Retrieval-Augmented Generation)"""
        try:
            # Step 1: Retrieve relevant context from vector database with domain validation
            relevant_chunks = embedding_service.search_similar_chunks(
                query=question,
                domain_ids=domain_ids,
                limit=limit,
                similarity_threshold=0.3,
                allowed_domain_ids=domain_ids  # Pass same list for validation
            )
            
            # Step 2: Build context from retrieved chunks
            context_parts = []
            sources = []
            
            for chunk in relevant_chunks:
                context_parts.append(chunk['content'])
                metadata = chunk.get('metadata', {})
                sources.append({
                    'document_id': metadata.get('document_id'),
                    'document_title': metadata.get('document_title', metadata.get('document_filename', 'Unknown')),
                    'similarity_score': chunk.get('similarity_score', 0.0),
                    'domain_id': chunk.get('domain_id')
                })
            
            context = "\n\n".join(context_parts) if context_parts else "No relevant information found."
            
            # Step 3: Build prompt with context
            system_prompt = """You are an AI assistant helping users find information from their company's knowledge base. 
            
Use the provided context to answer questions accurately and helpfully. If the context doesn't contain enough information to answer the question, say so clearly.

Always be concise but thorough, and cite the relevant information from the context when possible."""

            user_prompt = f"""Context from knowledge base:
{context}

Question: {question}

Please provide a helpful answer based on the context above."""

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]
            
            # Step 4: Generate response with LLM
            llm_response = await self.generate_response(messages)
            
            # Step 5: Return comprehensive result
            return {
                'question': question,
                'answer': llm_response['content'],
                'context_used': len(relevant_chunks) > 0,
                'sources': sources,
                'model_info': {
                    'model': llm_response['model'],
                    'usage': llm_response['usage']
                },
                'search_results': len(relevant_chunks)
            }
            
        except Exception as e:
            logger.error("Failed to process question with context", error=str(e))
            return {
                'question': question,
                'answer': f"Error processing question: {str(e)}",
                'context_used': False,
                'sources': [],
                'search_results': 0
            }
    
    async def chat_conversation(
        self, 
        messages: List[Dict[str, str]], 
        domain_ids: List[str],
        include_context: bool = True
    ) -> Dict[str, Any]:
        """Handle conversational chat with optional context retrieval"""
        try:
            # Get the latest user message for context retrieval
            latest_message = messages[-1]['content'] if messages else ""
            
            if include_context and latest_message:
                # Retrieve relevant context for the latest message with domain validation
                relevant_chunks = embedding_service.search_similar_chunks(
                    query=latest_message,
                    domain_ids=domain_ids,
                    limit=3,
                    similarity_threshold=0.3,
                    allowed_domain_ids=domain_ids  # Pass same list for validation
                )
                
                if relevant_chunks:
                    # Add context to the conversation
                    context = "\n".join([chunk['content'] for chunk in relevant_chunks])
                    context_message = {
                        "role": "system", 
                        "content": f"Relevant information from knowledge base:\n{context}"
                    }
                    messages = [context_message] + messages
            
            # Generate response
            response = await self.generate_response(messages)
            
            return {
                'response': response['content'],
                'model_info': {
                    'model': response['model'],
                    'usage': response['usage']
                },
                'context_included': include_context and len(relevant_chunks) > 0 if include_context else False
            }
            
        except Exception as e:
            logger.error("Failed to process chat conversation", error=str(e))
            return {
                'response': f"Error in conversation: {str(e)}",
                'context_included': False
            }


# Global LLM service instance
llm_service = LLMService()

