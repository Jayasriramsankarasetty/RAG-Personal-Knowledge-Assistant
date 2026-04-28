"""Document splitter module for RAG chatbot with smart chunking."""

from typing import List, Dict


def split_text(text: str, chunk_size: int = 800, overlap: int = 100) -> List[str]:
    """
    Split text into overlapping chunks (500-1000 size recommended).
    
    Args:
        text: Text to split
        chunk_size: Size of each chunk in characters (default: 800)
        overlap: Overlap between chunks (default: 100)
        
    Returns:
        List of text chunks
    """
    if not text or not text.strip():
        return []
    
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    
    if overlap >= chunk_size:
        raise ValueError("overlap must be less than chunk_size")
    
    chunks = []
    step = chunk_size - overlap
    
    for i in range(0, len(text), step):
        chunk = text[i:i + chunk_size]
        if chunk.strip():
            chunks.append(chunk)
    
    return chunks


def split_by_sentences(text: str, sentences_per_chunk: int = 5) -> List[str]:
    """
    Split text into chunks based on sentence boundaries.
    
    Args:
        text: Text to split
        sentences_per_chunk: Number of sentences per chunk (default: 5)
        
    Returns:
        List of text chunks
    """
    import re
    
    if not text or not text.strip():
        return []
    
    # Split by sentence-ending punctuation with lookahead
    sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = [s.strip() for s in sentences if s.strip()]
    
    if not sentences:
        return [text]
    
    chunks = []
    for i in range(0, len(sentences), sentences_per_chunk):
        chunk = ' '.join(sentences[i:i + sentences_per_chunk])
        if chunk.strip():
            chunks.append(chunk)
    
    return chunks


def split_documents(documents: List[Dict], chunk_size: int = 800, overlap: int = 100) -> List[Dict]:
    """
    Split multiple documents with metadata preservation.
    
    Args:
        documents: List of document dicts with 'content' and 'metadata' keys
        chunk_size: Size of each chunk in characters (default: 800)
        overlap: Overlap between chunks (default: 100)
        
    Returns:
        List of chunk dicts with 'content' and 'metadata' keys
    """
    all_chunks = []
    
    for doc in documents:
        content = doc.get("content", "")
        metadata = doc.get("metadata", {})
        
        # Split content into chunks
        chunks = split_text(content, chunk_size=chunk_size, overlap=overlap)
        
        for chunk_idx, chunk in enumerate(chunks):
            chunk_metadata = metadata.copy()
            chunk_metadata["chunk_index"] = chunk_idx
            chunk_metadata["chunk_size"] = len(chunk)
            
            all_chunks.append({
                "content": chunk,
                "metadata": chunk_metadata
            })
    
    return all_chunks


def split_documents_by_sentences(documents: List[Dict], sentences_per_chunk: int = 5) -> List[Dict]:
    """
    Split documents by sentence boundaries with metadata.
    
    Args:
        documents: List of document dicts with 'content' and 'metadata' keys
        sentences_per_chunk: Number of sentences per chunk (default: 5)
        
    Returns:
        List of chunk dicts with content and metadata
    """
    all_chunks = []
    
    for doc in documents:
        content = doc.get("content", "")
        metadata = doc.get("metadata", {})
        
        chunks = split_by_sentences(content, sentences_per_chunk=sentences_per_chunk)
        
        for chunk_idx, chunk in enumerate(chunks):
            chunk_metadata = metadata.copy()
            chunk_metadata["chunk_index"] = chunk_idx
            chunk_metadata["chunk_size"] = len(chunk)
            
            all_chunks.append({
                "content": chunk,
                "metadata": chunk_metadata
            })
    
    return all_chunks
