"""Phase 3: Embed all title chunks with FastEmbed (BAAI/bge-small-en-v1.5) and persist in ChromaDB."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import chromadb
from fastembed import TextEmbedding

ROOT = Path(__file__).resolve().parent.parent
CHUNKS_PATH = ROOT / "data" / "processed" / "chunks.json"
CHROMA_DIR = ROOT / "data" / "chroma"
COLLECTION_NAME = "movie_buddy_titles"
EMBED_MODEL = "BAAI/bge-small-en-v1.5"


def build_vector_store(
    chunks_path: Path = CHUNKS_PATH,
    chroma_dir: Path = CHROMA_DIR,
    batch_size: int = 128,
) -> chromadb.Collection:
    """Embed all chunks using FastEmbed ONNX and upsert into local persistent ChromaDB."""
    chunks: list[dict[str, Any]] = json.loads(chunks_path.read_text(encoding="utf-8"))

    chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(chroma_dir))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    model = TextEmbedding(model_name=EMBED_MODEL)
    texts = [c["text"] for c in chunks]
    embeddings = [vec.tolist() for vec in model.embed(texts, batch_size=batch_size)]

    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        collection.upsert(
            ids=[c["id"] for c in batch],
            embeddings=embeddings[start : start + batch_size],
            documents=[c["text"] for c in batch],
            metadatas=[c["metadata"] for c in batch],
        )

    return collection


def search_titles(
    query: str,
    n_results: int = 5,
    chroma_dir: Path = CHROMA_DIR,
) -> list[dict[str, Any]]:
    """Query the persistent ChromaDB collection using FastEmbed ONNX."""
    client = chromadb.PersistentClient(path=str(chroma_dir))
    collection = client.get_collection(name=COLLECTION_NAME)
    model = TextEmbedding(model_name=EMBED_MODEL)
    query_vec = next(model.embed([query])).tolist()

    res = collection.query(
        query_embeddings=[query_vec],
        n_results=n_results,
        include=["metadatas", "distances"],
    )
    hits: list[dict[str, Any]] = []
    for meta, dist in zip(res["metadatas"][0], res["distances"][0]):
        hits.append({"score": round(1.0 - dist, 4), **meta})
    return hits


if __name__ == "__main__":
    col = build_vector_store()
    print(f"Phase 3 complete: {col.count()} vectors persisted to {CHROMA_DIR}")
    results = search_titles("family thriller", n_results=5)
    print("\nTop 5 results for 'family thriller':")
    for r in results:
        print(r)
