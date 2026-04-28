"""Document loader module for RAG chatbot with PDF and text extraction."""

from pathlib import Path
from typing import List, Dict, Tuple
import os


def load_pdf(file_path: str) -> Tuple[List[str], Dict]:
    """
    Load text from PDF file with metadata.
    
    Args:
        file_path: Path to PDF file
        
    Returns:
        Tuple of (text chunks list, metadata dict)
    """
    try:
        from PyPDF2 import PdfReader
    except ImportError:
        raise ImportError("PyPDF2 not installed. Install it with: pip install PyPDF2")
    
    pdf_path = Path(file_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {file_path}")
    
    texts = []
    metadata = {
        "source": str(pdf_path),
        "file_type": "pdf",
        "file_name": pdf_path.name,
    }
    
    try:
        reader = PdfReader(pdf_path)
        metadata["total_pages"] = len(reader.pages)
        
        for page_num, page in enumerate(reader.pages):
            text = page.extract_text()
            if text.strip():
                # Add page metadata
                page_text = f"[Page {page_num + 1}]\n{text}"
                texts.append(page_text)
        
        if not texts:
            print(f"Warning: No text extracted from {file_path}")
            
    except Exception as e:
        raise ValueError(f"Error reading PDF {file_path}: {str(e)}")
    
    return texts, metadata


def load_text_file(file_path: str) -> Tuple[str, Dict]:
    """
    Load text from text file with metadata.
    
    Args:
        file_path: Path to text file
        
    Returns:
        Tuple of (text content, metadata dict)
    """
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    metadata = {
        "source": str(file_path),
        "file_type": "text",
        "file_name": file_path.name,
    }
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            metadata["file_size"] = len(content)
            return content, metadata
    except Exception as e:
        raise ValueError(f"Error reading file {file_path}: {str(e)}")


def load_documents(data_dir: str = "data") -> List[Dict]:
    """
    Load all documents from a directory with metadata.
    
    Args:
        data_dir: Path to directory containing documents
        
    Returns:
        List of dicts with 'content' and 'metadata' keys
    """
    data_path = Path(data_dir)
    if not data_path.exists():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")
    
    documents = []
    
    # Load PDF files
    for pdf_file in sorted(data_path.glob("*.pdf")):
        try:
            print(f"Loading PDF: {pdf_file.name}")
            texts, metadata = load_pdf(str(pdf_file))
            for text in texts:
                documents.append({
                    "content": text,
                    "metadata": metadata.copy()
                })
            print(f"  ✓ Extracted {len(texts)} pages")
        except Exception as e:
            print(f"✗ Failed to load PDF {pdf_file}: {str(e)}")
    
    # Load text files
    for txt_file in sorted(data_path.glob("*.txt")):
        try:
            print(f"Loading text file: {txt_file.name}")
            text, metadata = load_text_file(str(txt_file))
            documents.append({
                "content": text,
                "metadata": metadata
            })
            print(f"  ✓ Loaded {len(text)} characters")
        except Exception as e:
            print(f"✗ Failed to load text file {txt_file}: {str(e)}")
    
    if not documents:
        print(f"Warning: No documents found in {data_dir}")
    
    return documents
