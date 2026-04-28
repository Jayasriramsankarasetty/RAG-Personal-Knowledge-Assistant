"""Main RAG Chatbot Application with FAISS Vector Store and LangChain."""

import os
from typing import Optional, Tuple, List
from dotenv import load_dotenv

from utils.loader import load_documents
from utils.splitter import split_documents
from utils.vectorstore import create_vector_store, retrieve_context


class RAGChatBot:
    """Retrieval-Augmented Generation Chatbot using FAISS."""
    
    def __init__(self, data_dir: str = "data"):
        """
        Initialize RAG chatbot.
        
        Args:
            data_dir: Directory containing documents
        """
        self.data_dir = data_dir
        self.documents = []
        self.chunks = []
        self.vector_store = None
        self.chunk_size = 800      # 500-1000 range
        self.overlap = 200
        self.num_results = 5
    
    def load_and_index_documents(self):
        """
        Complete RAG pipeline:
        1. Load PDF → Extract text
        2. Split text into chunks (500-1000)
        3. Create embeddings
        4. Store in FAISS
        """
        print("\n" + "="*60)
        print("🔄 RAG PIPELINE: Loading and Indexing Documents")
        print("="*60)
        
        # Step 1: Load PDF → Extract text
        print("\n📄 [Step 1] Loading documents from:", self.data_dir)
        try:
            self.documents = load_documents(self.data_dir)
            if not self.documents:
                print("⚠️  No documents found in data directory")
                return False
            print(f"✅ Loaded {len(self.documents)} document pages")
        except Exception as e:
            print(f"❌ Error loading documents: {str(e)}")
            raise
        
        # Step 2: Split text into chunks
        print(f"\n✂️  [Step 2] Splitting documents into chunks")
        print(f"   - Chunk size: {self.chunk_size} characters")
        print(f"   - Overlap: {self.overlap} characters")
        try:
            self.chunks = split_documents(self.documents, chunk_size=self.chunk_size, overlap=self.overlap)
            print(f"✅ Created {len(self.chunks)} text chunks")
        except Exception as e:
            print(f"❌ Error splitting documents: {str(e)}")
            raise
        
        # Step 3 & 4: Create embeddings and store in FAISS
        print(f"\n🤖 [Step 3&4] Creating embeddings and FAISS vector store")
        print("   This may take a moment on first run...")
        try:
            self.vector_store = create_vector_store(self.chunks)
            print(f"✅ Vector store ready with {len(self.vector_store)} documents")
            print("\n" + "="*60)
            print("✨ RAG Pipeline Complete!")
            print("="*60 + "\n")
            return True
        except Exception as e:
            print(f"❌ Error creating vector store: {str(e)}")
            raise
    
    def query(self, question: str, num_results: Optional[int] = None) -> Tuple[str, List[tuple]]:
        """
        Query the chatbot using FAISS similarity search.
        
        Args:
            question: User question
            num_results: Number of context documents to retrieve
            
        Returns:
            Tuple of (response, retrieved_results)
        """
        if num_results is None:
            num_results = self.num_results
        
        if self.vector_store is None:
            return "Error: Vector store not initialized. Please load documents first.", []
        
        # Query FAISS
        print(f"\n🔍 Searching FAISS index for: '{question}'")
        results = self.vector_store.search(question, k=num_results)
        
        if not results:
            return "I could not find relevant information in the documents.", []
        
        # Retrieve context
        context = retrieve_context(self.vector_store, question, k=num_results)
        
        # Generate response
        response = self._generate_response(question, context, results)
        return response, results
    
    def _generate_response(self, question: str, context: str, results: List[tuple]) -> str:
        """
        Generate response using OpenAI API or fallback to context display.
        
        Args:
            question: User question
            context: Retrieved context with relevance scores
            results: Search results with similarity scores
            
        Returns:
            Generated response
        """
        # Try to use OpenAI API for better responses
        llm_response = self._generate_with_llm(question, context)
        if llm_response:
            return llm_response
        
        # Fallback: Show retrieval results with context
        print("ℹ️ Showing context-based results...")
        response = f"📋 **Retrieved {len(results)} relevant chunks:**\n"
        response += "-" * 60 + "\n"
        
        for i, (doc, score) in enumerate(results, 1):
            response += f"\n[{i}] Relevance: {score:.1%}\n"
            response += f"{doc[:200]}...\n"
        
        response += "\n" + "-" * 60 + "\n"
        response += "💡 **Full Context:**\n"
        response += context
        
        return response
    
    def _generate_with_llm(self, question: str, context: str) -> Optional[str]:
        """
        Generate response using OpenAI API with comprehensive error handling.
        
        Args:
            question: User question
            context: Retrieved context
            
        Returns:
            Generated response or None if API unavailable
        """
        api_key = os.getenv("OPENAI_API_KEY")
        
        if not api_key:
            print("⚠️ No OPENAI_API_KEY found in .env - using context-only mode")
            return None
        
        if not api_key.startswith("sk-"):
            print("⚠️ Invalid OPENAI_API_KEY format - should start with 'sk-'")
            return None
        
        try:
            from openai import OpenAI
            
            print("🔌 Connecting to OpenAI API...")
            # Set API key in environment and initialize client
            os.environ["OPENAI_API_KEY"] = api_key
            client = OpenAI()
            
            system_prompt = """You are a helpful AI assistant. Answer questions based on the provided context.
If the answer is not in the context, say "I don't have enough information in the documents."
Keep responses concise, informative, and well-structured."""
            
            user_message = f"""Context from documents:
{context}

---

Question: {question}

Please answer the question based on the context above."""
            
            print("🤖 Generating response with GPT-3.5-turbo...")
            
            response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.7,
                max_tokens=1000
            )
            
            ai_response = response.choices[0].message.content
            print("✅ Response generated successfully!")
            
            return f"""🤖 **AI Response:**
{ai_response}

📚 **Source Information:**
Document chunks were used to generate this response. 
Relevance scores show how closely each source matches your query."""
            
        except ImportError as e:
            print(f"⚠️ Missing OpenAI library: {str(e)}")
            print("   Install with: pip install openai>=1.0")
            return None
            
        except Exception as e:
            error_type = type(e).__name__
            error_msg = str(e)
            print(f"⚠️ Error calling OpenAI API ({error_type}): {error_msg}")
            
            # Check for common errors
            if "authentication" in error_msg.lower() or "401" in str(e):
                print("   → Check that your OPENAI_API_KEY is correct in .env")
            elif "rate_limit" in error_msg.lower() or "429" in str(e):
                print("   → Rate limit exceeded. Wait a moment and try again.")
            elif "timeout" in error_msg.lower():
                print("   → Connection timeout. Check your internet connection.")
            elif "insufficient_quota" in error_msg.lower():
                print("   → Insufficient API quota. Check your OpenAI account billing.")
            
            return None
    
    def interactive_session(self):
        """Start interactive chat session using FAISS."""
        if self.vector_store is None:
            print("Error: Vector store not initialized")
            return
        
        print("\n" + "="*60)
        print("🤖 RAG CHATBOT - FAISS Powered")
        print("="*60)
        print(f"📊 Indexed {len(self.vector_store)} document chunks")
        print("\n💬 Commands:")
        print("  - Type your question")
        print("  - Type 'stats' for statistics")
        print("  - Type 'quit' or 'exit' to exit")
        print("="*60 + "\n")
        
        while True:
            try:
                user_input = input("You: ").strip()
                
                if not user_input:
                    continue
                
                if user_input.lower() == 'stats':
                    self._print_stats()
                    continue
                
                if user_input.lower() in ['quit', 'exit']:
                    print("\n👋 Goodbye!")
                    break
                
                response, results = self.query(user_input)
                print(f"\n🤖 Bot:\n{response}\n")
                
            except KeyboardInterrupt:
                print("\n\n👋 Goodbye!")
                break
            except Exception as e:
                print(f"❌ Error: {str(e)}\n")
    
    def _print_stats(self):
        """Print RAG system statistics."""
        if self.vector_store is None:
            print("Vector store not initialized")
            return
        
        print("\n" + "="*60)
        print("📊 RAG SYSTEM STATISTICS")
        print("="*60)
        print(f"Total document chunks: {len(self.vector_store)}")
        print(f"Chunk size: {self.chunk_size} characters")
        print(f"Overlap: {self.overlap} characters")
        print(f"Source documents: {len(self.documents)}")
        print("="*60 + "\n")


def main():
    """Main entry point."""
    # Load environment variables
    load_dotenv()
    
    # Initialize chatbot
    chatbot = RAGChatBot(data_dir="data")
    
    # Build RAG pipeline
    try:
        success = chatbot.load_and_index_documents()
        if not success:
            print("Failed to load documents. Please add PDF/text files to the 'data' directory.")
            return
    except Exception as e:
        print(f"❌ Failed to initialize chatbot: {str(e)}")
        return
    
    # Start interactive session
    chatbot.interactive_session()


if __name__ == "__main__":
    main()

