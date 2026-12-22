from ingestion.chunker import chunk_pdf
from ingestion.embedder import embed_text
from db.qdrant import create_collection, store_embeddings


def ingest_pdf(pdf_path, document_id, filename):
    chunks = chunk_pdf(pdf_path)

    embeddings = embed_text(chunks, document_id=document_id, filename=filename)

    if embeddings:
        vector_size = len(embeddings[0]["embedding"])
        create_collection(vector_size)
        store_embeddings(embeddings)

    return{
        "chunks": len(chunks),
        "vectors": len(embeddings)
    }