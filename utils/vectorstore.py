"""Vector store module for RAG chatbot using FAISS and embeddings."""

from typing import List, Tuple, Optional
import numpy as np


class FAISSVectorStore:
    """Vector store using FAISS for similarity search with embeddings."""
    
    def __init__(self, embedding_model=None):
        """
        Initialize FAISS vector store.
        
        Args:
            embedding_model: Embedding model (HuggingFace SentenceTransformer)
        """
        import faiss
        self.faiss = faiss
        self.documents = []
        self.metadata = []
        self.index = None
        self.embedding_model = embedding_model
        self.embeddings = None
    
    def _get_embeddings(self, texts: List[str]) -> np.ndarray:
        """
        Generate embeddings for texts.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            Numpy array of embeddings
        """
        if self.embedding_model is None:
            raise RuntimeError("Embedding model not initialized")
        
        print(f"Generating embeddings for {len(texts)} texts...")
        embeddings = self.embedding_model.encode(texts, show_progress_bar=True)
        return np.array(embeddings).astype('float32')
    
    def add_documents(self, texts: List) -> int:
        """
        Add documents to vector store and create embeddings.
        
        Args:
            texts: List of document texts (strings) or dicts with 'content' key
            
        Returns:
            Number of documents added
        """
        if not texts:
            return 0
        
        # Extract text content - handle both strings and dicts
        text_content = []
        self.metadata = []
        
        for item in texts:
            if isinstance(item, dict):
                # Handle dict with 'content' and 'metadata' keys
                text_content.append(item.get('content', ''))
                self.metadata.append(item.get('metadata', {}))
            else:
                # Handle plain strings
                text_content.append(str(item))
                self.metadata.append({})
        
        # Generate embeddings
        embeddings = self._get_embeddings(text_content)
        
        # Create FAISS index if not exists
        if self.index is None:
            dimension = embeddings.shape[1]
            self.index = self.faiss.IndexFlatL2(dimension)  # L2 distance
        
        # Add embeddings to index
        self.index.add(embeddings)
        
        # Store documents and embeddings
        self.documents.extend(text_content)
        if self.embeddings is None:
            self.embeddings = embeddings
        else:
            self.embeddings = np.vstack([self.embeddings, embeddings])
        
        print(f"Added {len(text_content)} documents to vector store. Total: {len(self.documents)}")
        return len(text_content)
    
    def search(self, query: str, k: int = 5) -> List[Tuple[str, float]]:
        """
        Search for similar documents using FAISS.
        
        Args:
            query: Search query
            k: Number of results to return
            
        Returns:
            List of (document, similarity_score) tuples
        """
        if self.index is None or len(self.documents) == 0:
            return []
        
        # Generate embedding for query
        query_embedding = self.embedding_model.encode([query])
        query_embedding = np.array(query_embedding).astype('float32')
        
        # Search in FAISS index
        distances, indices = self.index.search(query_embedding, min(k, len(self.documents)))
        
        results = []
        for i, idx in enumerate(indices[0]):
            if idx < len(self.documents):
                # Convert L2 distance to similarity score (0-1)
                distance = distances[0][i]
                # Smaller distance = higher similarity
                similarity = 1 / (1 + distance)
                results.append((self.documents[int(idx)], similarity))
        
        return results
    
    def get_all_documents(self) -> List[str]:
        """Get all documents in store."""
        return self.documents.copy()
    
    def clear(self):
        """Clear all documents and index."""
        self.documents = []
        self.metadata = []
        self.index = None
        self.embeddings = None
    
    def __len__(self) -> int:
        """Get number of documents."""
        return len(self.documents)


def create_vector_store(documents: List) -> FAISSVectorStore:
    """
    Create and populate a FAISS vector store with embeddings.
    
    Args:
        documents: List of document chunks (strings or dicts with 'content' key)
        
    Returns:
        Populated FAISSVectorStore instance
    """
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        raise ImportError("sentence-transformers not installed. Install with: pip install sentence-transformers")
    
    print("Loading embedding model (this may take a moment)...")
    embedding_model = SentenceTransformer('all-MiniLM-L6-v2')  # Lightweight, fast model
    
    store = FAISSVectorStore(embedding_model=embedding_model)
    store.add_documents(documents)
    return store


def retrieve_context(store: FAISSVectorStore, query: str, k: int = 5) -> str:
    """
    Retrieve context from FAISS vector store for a query.
    
    Args:
        store: FAISSVectorStore instance
        query: Search query
        k: Number of documents to retrieve
        
    Returns:
        Concatenated context from top k documents with similarity scores
    """
    results = store.search(query, k=k)
    
    if not results:
        return ""
    
    context_parts = []
    for i, (doc, score) in enumerate(results, 1):
        relevance = f"[Relevance: {score:.2%}]"
        context_parts.append(f"{relevance}\n{doc}")
    
    return "\n\n---\n\n".join(context_parts)
