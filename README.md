# Hybrid RAG Chat

A local Retrieval-Augmented Generation (RAG) chat application with a **FastAPI** backend and a **Streamlit** frontend. Upload PDFs, index them in Qdrant, and ask questions answered with **hybrid retrieval (BM25 + vector search)**, **cross-encoder reranking**, and a local **Ollama** LLM.

## How It Works

### Ingestion (`POST /upload/`)
1. Validates that the uploaded file has `content_type == "application/pdf"` and saves it to `backend/uploads/` with a UUID filename.
2. Converts and chunks the PDF using Docling (`DocumentConverter` + `HybridChunker`).
3. Embeds each chunk with Ollama (`nomic-embed-text`).
4. Creates the Qdrant collection `documents` (cosine distance) if it does not already exist, then upserts each chunk's vector and payload (`text`, `document_id`, `filename`, `chunk_index`).

### Hybrid Search, Reranking, and Generation (`POST /chat/`)
1. **Vector search** embeds the question with Ollama (`nomic-embed-text`) and queries Qdrant (`client.query_points`) for the top `limit * 4` chunks (20 for the default `limit=5`).
2. **Keyword search** scrolls chunks from Qdrant and scores them with `rank_bm25` (`BM25Okapi`) using whitespace tokenization (`text.split()`), taking the top `limit * 4` chunks.
3. **Merge & deduplicate** combines both candidate lists by `(document_id, chunk_index)`.
4. **Reranking** scores each `(question, chunk_text)` pair with `sentence-transformers` (`cross-encoder/ms-marco-MiniLM-L-6-v2`), sorts descending, and returns the top `limit` (5) chunks.
5. **Generation** sends the retrieved context, question, and in-memory session history to Ollama (`qwen3.5:4b`), stores the turn in memory, and returns the answer and source texts.

## Tech Stack

- **Backend API:** FastAPI, Uvicorn, Pydantic, `python-multipart`
- **PDF Parsing & Chunking:** Docling (`DocumentConverter`, `HybridChunker`)
- **Vector Database:** Qdrant (`qdrant-client`)
- **Embeddings & LLM:** Ollama (`nomic-embed-text`, `qwen3.5:4b`)
- **Keyword Search:** `rank-bm25` (`BM25Okapi`)
- **Reranking:** `sentence-transformers` (`cross-encoder/ms-marco-MiniLM-L-6-v2`)
- **Frontend:** Streamlit, `requests`

## Project Structure

```text
HybridRAG/
├── .gitignore
├── requirements.txt
├── README.md
├── backend/
│   ├── main.py
│   ├── api/
│   │   ├── chat.py
│   │   ├── document.py
│   │   └── upload.py
│   ├── db/
│   │   └── qdrant.py
│   ├── ingestion/
│   │   ├── chunker.py
│   │   ├── embedder.py
│   │   └── pipeline.py
│   ├── llm/
│   │   └── chat.py
│   ├── memory/
│   │   └── history.py
│   ├── rag/
│   │   └── pipeline.py
│   └── retrieval/
│       ├── hybrid_search.py
│       ├── keyword_search.py
│       ├── rerank.py
│       ├── retriever.py
│       └── vector_search.py
└── frontend/
    └── app.py
```

## Setup

### 1. Install Python dependencies

Create and activate a virtual environment (or separate virtual environments for backend and frontend), then install from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Start Qdrant

The backend connects to Qdrant at `localhost:6333` and uses the collection name `documents`. For example, with Docker:

```powershell
docker run -p 6333:6333 -v "${PWD}\qdrant_storage:/qdrant/storage" qdrant/qdrant
```

### 3. Install Ollama and pull the models

Pull the exact models referenced in the backend code:

```powershell
ollama pull nomic-embed-text
ollama pull qwen3.5:4b
```

Make sure Ollama is running locally before uploading PDFs or sending chat messages.

> The cross-encoder model (`cross-encoder/ms-marco-MiniLM-L-6-v2`) is downloaded by `sentence-transformers` the first time the backend imports `retrieval/rerank.py`.

### 4. Run the backend

Start Uvicorn from inside `backend/` so its relative imports resolve:

```powershell
cd backend
uvicorn main:app --reload
```

The API runs at `http://localhost:8000`.

### 5. Run the frontend

In a separate terminal, start Streamlit from inside `frontend/`:

```powershell
cd frontend
streamlit run app.py
```

The frontend connects to `http://localhost:8000` (`BACKEND_URL` in `frontend/app.py`).

## API Endpoints

| Method | Path | Description |
| ------ | ---- | ----------- |
| `GET` | `/` | Returns `{"message": "Rag API"}` |
| `POST` | `/upload/` | Uploads a PDF (`multipart/form-data` field `file`), chunks it, embeds it, and stores it in Qdrant |
| `GET` | `/documents/` | Lists indexed documents (`document_id`, `filename`, `chunks`) |
| `DELETE` | `/documents/{document_id}` | Deletes a document's vectors from Qdrant |
| `POST` | `/chat/` | Accepts `{"question": "...", "session_id": "..."}` and returns `{"answer": "...", "sources": [{"text": "..."}]}` |

## Current Notes & Limitations

- Chat history is stored in memory (`backend/memory/history.py`) and is cleared when the backend restarts.
- `DELETE /documents/{document_id}` deletes the document's points from Qdrant, not the uploaded PDF file in `backend/uploads/`.
- The `documents` collection in Qdrant is created on the first PDF upload, so listing documents before uploading a PDF will return an error until a collection exists.
- The `/chat/` endpoint returns source `text` without `filename`, so the frontend source expanders fall back to the label `"Source"`.
- No authentication is implemented; intended for local use.
