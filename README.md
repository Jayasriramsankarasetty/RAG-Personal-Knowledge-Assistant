# Personalised RAG Chatbot with FAISS

A high-performance Retrieval-Augmented Generation (RAG) Chatbot using FAISS vector search and embeddings. Ask questions about your documents and get contextually relevant answers.

## Features

✨ **Complete RAG Pipeline:**
1. **PDF Loader** - Extract text from PDFs and text files
2. **Text Splitter** - Intelligent chunking (500-1000 char chunks)
3. **Embeddings** - Generate semantic embeddings using SentenceTransformers
4. **FAISS Index** - Fast similarity search with FAISS
5. **Query & Retrieve** - Find relevant chunks with similarity scores

🚀 **Performance:**
- Fast L2 distance-based similarity search via FAISS
- Semantic understanding using pre-trained embeddings
- Efficient batch embedding generation
- Relevance scoring with percentages

## Project Structure

```
PersonalisedRAGChatBot/
├── app.py                    # Main RAG chatbot application
├── data/                     # Document directory (add your files here)
│   └── sample.txt            # Example document
├── utils/
│   ├── __init__.py          # Package marker
│   ├── loader.py            # Document loading (step 1)
│   ├── splitter.py          # Text chunking (step 2)
│   └── vectorstore.py       # FAISS + embeddings (steps 3-4)
├── .env                     # Environment configuration
├── requirements.txt         # Python dependencies
└── README.md                # This file
```

## Complete RAG Pipeline

```
┌─────────────────────────────────────────────────────────────┐
│                    RAG PIPELINE FLOW                          │
└─────────────────────────────────────────────────────────────┘

📄 [Step 1: Load PDF]
   └─> Extract text from PDFs/TXT files
       ↓
✂️  [Step 2: Split Text]
   └─> Create chunks (500-1000 characters)
       ↓
🤖 [Step 3: Generate Embeddings]
   └─> SentenceTransformer: all-MiniLM-L6-v2
       ↓
🔍 [Step 4: Store in FAISS]
   └─> IndexFlatL2 (L2 distance metric)
       ↓
💬 [Query Time]
   └─> Search FAISS index
       ├─> Get top-K similar chunks
       └─> Return with relevance scores
```

## Installation

### Prerequisites
- Python 3.8+
- pip (Python package manager)

### Setup

1. **Navigate to project**:
   ```bash
   cd d:\PersonalisedRAGChatBot
   ```

2. **Create & activate virtual environment**:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
   
   **Note**: First run downloads embedding model (~60MB)

## Configuration

Edit `.env` file:

```env
# Data directory
DATA_DIR=data

# API Keys (optional, for future LLM integration)
# OPENAI_API_KEY=your_key_here
# HUGGING_FACE_API_KEY=your_key_here

# Vector store settings
CHUNK_SIZE=800         # Characters per chunk (500-1000 recommended)
OVERLAP=200            # Character overlap between chunks

# Search settings
NUM_RESULTS=5          # Top-K chunks to retrieve per query

# Debug mode
DEBUG=False
```

## Usage

### Quick Start

1. **Add documents** to `data/` folder:
   ```
   data/
   ├── document1.pdf
   ├── document2.txt
   └── sample.txt
   ```

2. **Run chatbot**:
   ```bash
   python app.py
   ```

3. **Interactive chat**:
   ```
   📊 Indexed 45 document chunks
   
   💬 Commands:
     - Type your question
     - Type 'stats' for statistics
     - Type 'quit' or 'exit' to exit
   
   You: What is machine learning?
   
   🤖 Bot:
   📋 Retrieved 5 relevant chunks:
   ────────────────────────────────
   [1] Relevance: 89.3%
   ```

### Programmatic Usage

```python
from app import RAGChatBot

# Initialize
chatbot = RAGChatBot(data_dir="data")

# Load and index (builds FAISS index)
chatbot.load_and_index_documents()

# Query
response, results = chatbot.query("Your question here", num_results=5)
print(response)

# Stats
print(f"Chunks indexed: {len(chatbot.vector_store)}")
```

## Module Details

### 1️⃣ loader.py (Document Extraction)

Loads all PDFs and TXT files from a directory:

```python
from utils.loader import load_documents

documents = load_documents("data/")
# Returns: List of text strings (one per page/file)
```

**Supported formats:**
- `.pdf` - PDF files (PyPDF2)
- `.txt` - Text files (UTF-8)

### 2️⃣ splitter.py (Text Chunking)

Split documents into 500-1000 character chunks with overlap:

```python
from utils.splitter import split_documents

chunks = split_documents(documents, chunk_size=800, overlap=200)
# Returns: List of text chunks (~800 chars each)
```

### 3️⃣ vectorstore.py (FAISS + Embeddings)

Creates FAISS index with semantic embeddings:

```python
from utils.vectorstore import create_vector_store, retrieve_context

store = create_vector_store(chunks)
# Uses: SentenceTransformer (all-MiniLM-L6-v2)

results = store.search("query", k=5)
# Returns: [(text, similarity_score), ...]
```

**Technical Details:**
- **Embedding Model**: SentenceTransformer `all-MiniLM-L6-v2`
- **Dimension**: 384-dimensional vectors
- **Index Type**: FAISS IndexFlatL2 (L2 euclidean distance)
- **Similarity**: Converted from L2 distance (0-1 scale)

### 4️⃣ app.py (Main Application)

Complete RAG chatbot orchestrating the pipeline:

```
Load Documents → Split Text → Generate Embeddings 
   ↓              ↓              ↓
loader.py    splitter.py    vectorstore.py
                            ↓
                        FAISS Index
                            ↓
                    Query & Retrieve Context
```

## Adding Documents

Place files in `data/` folder:

```bash
data/
├── manual.pdf              # Your PDF manual
├── guide.txt               # Guidelines
└── sample.txt              # Example provided
```

Supported formats:
- `.pdf` - PDF files (text-based, not scanned)
- `.txt` - Text files (UTF-8 encoded)

**Reload chatbot** to index new documents.

## Troubleshooting

| Issue | Solution |
|-------|----------|
| No documents found | Add PDF/TXT files to `data/` folder |
| Embedding model download error | Check internet connection |
| PDF extraction errors | Ensure PDFs are text-based (not scanned images) |
| FAISS import error | Run `pip install faiss-cpu` |

## Performance Tips

- **Chunk Size**: 800-1000 for context preservation, 500 for granularity
- **Overlap**: 200-300 improves continuity
- **K Results**: Balance between relevance and speed
- **First Run**: Embedding model downloads (~60MB) on first use

## Future Enhancements

- [ ] OpenAI GPT integration for response generation
- [ ] LangChain integration for agent workflows
- [ ] Streaming responses
- [ ] Multi-language support
- [ ] Web UI (Flask/Streamlit)
- [ ] Persistent FAISS indexes (save/load)
- [ ] Conversational memory

## Dependencies

```
faiss-cpu           # Fast similarity search
sentence-transformers  # Embedding generation
PyPDF2              # PDF text extraction
python-dotenv       # Configuration management
langchain           # LLM framework integration
```

See [requirements.txt](requirements.txt) for full list.

## License

MIT License

## Support

- Check README for common questions
- Test with `sample.txt` first
- Use 'stats' command for debugging
