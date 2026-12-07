
"""Phase 4: Hybrid retrieval (rule-based metadata filters + FastEmbed + ChromaDB cosine search)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import chromadb
from fastembed import TextEmbedding

ROOT = Path(__file__).resolve().parent.parent
CHROMA_DIR = ROOT / "data" / "chroma"
COLLECTION_NAME = "movie_buddy_titles"
EMBED_MODEL = "BAAI/bge-small-en-v1.5"

LANGUAGES = [
    "Kannada",
    "Hindi",
    "Tamil",
    "Telugu",
    "Malayalam",
    "English",
    "Bengali",
    "Marathi",
]

PLATFORMS = {
    "netflix": "Netflix",
    "amazon prime": "Amazon Prime Video",
    "prime video": "Amazon Prime Video",
    "prime": "Amazon Prime Video",
    "hotstar": "Disney+ Hotstar",
    "disney+": "Disney+ Hotstar",
    "disney": "Disney+ Hotstar",
}

_MODEL: TextEmbedding | None = None
_COLLECTION: chromadb.Collection | None = None


def _get_model() -> TextEmbedding:
    global _MODEL

    if _MODEL is None:
        _MODEL = TextEmbedding(model_name=EMBED_MODEL)

    return _MODEL


def _get_collection(chroma_dir: Path = CHROMA_DIR) -> chromadb.Collection:
    global _COLLECTION

    if _COLLECTION is None:
        client = chromadb.PersistentClient(path=str(chroma_dir))
        _COLLECTION = client.get_collection(name=COLLECTION_NAME)

    return _COLLECTION


def parse_query(query: str) -> dict[str, Any]:
    """Extract structured metadata filters and semantic vibe from a natural language query."""

    q_low = query.lower()

    langs = [
        lang for lang in LANGUAGES
        if re.search(rf"\b{lang.lower()}\b", q_low)
    ]

    media_type: str | None = None

    if re.search(r"\b(series|tv show|show|shows|web series)\b", q_low):
        media_type = "series"
    elif re.search(r"\b(movie|movies|film|films)\b", q_low):
        media_type = "movie"

    is_free = bool(re.search(r"\bfree\b|\bfree to watch\b", q_low))

    max_runtime: int | None = None

    m_hr = re.search(
        r"(?:under|less than|below|<)\s*(\d+(?:\.\d+)?)\s*(?:hr|hrs|hour|hours)",
        q_low,
    )

    m_min = re.search(
        r"(?:under|less than|below|<)\s*(\d+)\s*(?:min|mins|minutes)",
        q_low,
    )

    if m_hr:
        max_runtime = int(float(m_hr.group(1)) * 60)
    elif m_min:
        max_runtime = int(m_min.group(1))

    platform: str | None = None

    for key, canonical in PLATFORMS.items():
        if key in q_low:
            platform = canonical
            break

    more_like: str | None = None

    m_like = re.search(r"more like\s+(.+)", query, re.I)

    if m_like:
        more_like = m_like.group(1).strip().strip("\"'?.!")

    return {
        "languages": langs,
        "type": media_type,
        "is_free": is_free,
        "max_runtime_mins": max_runtime,
        "platform": platform,
        "more_like": more_like,
    }


def _build_where(filters: dict[str, Any]) -> dict[str, Any] | None:
    """Build ChromaDB metadata filters."""

    clauses: list[dict[str, Any]] = []

    if filters["languages"]:
        if len(filters["languages"]) == 1:
            clauses.append({
                "language": {"$eq": filters["languages"][0]}
            })
        else:
            clauses.append({
                "language": {"$in": filters["languages"]}
            })

    if filters["type"]:
        clauses.append({
            "type": {"$eq": filters["type"]}
        })

    if filters["is_free"]:
        clauses.append({
            "is_free": {"$eq": True}
        })

    if filters["max_runtime_mins"]:
        clauses.append({
            "runtime_mins": {"$gt": 0}
        })
        clauses.append({
            "runtime_mins": {"$lte": filters["max_runtime_mins"]}
        })

    if not clauses:
        return None

    if len(clauses) == 1:
        return clauses[0]

    return {"$and": clauses}


def retrieve(
    query: str,
    n_results: int = 5,
    chroma_dir: Path = CHROMA_DIR,
) -> dict[str, Any]:
    """Run hybrid retrieval against ChromaDB and return top matches."""

    filters = parse_query(query)

    collection = _get_collection(chroma_dir)
    model = _get_model()

    exclude_id: str | None = None
    search_text = query

    if filters["more_like"]:
        anchor_res = collection.get(
            where={"title": {"$eq": filters["more_like"]}},
            include=["documents"],
        )

        if not anchor_res["ids"]:
            return {
                "status": "no_match",
                "filters": filters,
                "results": [],
                "message": (
                    f"'{filters['more_like']}' was not found "
                    "in the 3,000-title dataset."
                ),
            }

        exclude_id = anchor_res["ids"][0]
        search_text = anchor_res["documents"][0]

    query_vec = next(model.embed([search_text])).tolist()

    where_clause = _build_where(filters)

    fetch_k = (
        n_results * 3
        if (filters["platform"] or exclude_id)
        else n_results
    )

    res = collection.query(
        query_embeddings=[query_vec],
        n_results=fetch_k,
        where=where_clause,
        include=["metadatas", "distances"],
    )

    # Store retrieved dataset records.
    hits: list[dict[str, Any]] = []

    for tid, meta, dist in zip(
        res["ids"][0],
        res["metadatas"][0],
        res["distances"][0],
    ):
        if exclude_id and tid == exclude_id:
            continue

        if (
            filters["platform"]
            and filters["platform"] not in meta.get("platforms", "")
        ):
            continue

        hits.append({
            "score": round(1.0 - dist, 4),
            **meta,
            "title_id": tid,
        })

        if len(hits) >= n_results:
            break

    if not hits:
        active = [
            key for key, value in filters.items()
            if value and key != "more_like"
        ]

        return {
            "status": "no_match",
            "filters": filters,
            "results": [],
            "message": (
                f"No titles matched all filters "
                f"({', '.join(active) or 'query'}). "
                "Try relaxing one filter "
                "(e.g., free to watch, runtime, or language)."
            ),
        }

    return {
        "status": "ok",
        "filters": filters,
        "results": hits,
        "message": "",
    }


if __name__ == "__main__":

    questions = [
        "Something light about friendship, Kannada or Hindi, under 2 hours",
        "More like Yajamana",
        "Kannada comedy free to watch",
    ]

    for question in questions:
        output = retrieve(question, n_results=5)

        print(f"\n=== QUERY: {question} ===")
        print("Status:", output["status"])
        print("Filters:", output["filters"])

        if output["status"] == "no_match":
            print("Message:", output["message"])

        for index, result in enumerate(output["results"], 1):
            print(
                f"{index}. "
                f"[{result['score']}] "
                f"{result.get('title')} "
                f"({result.get('language')}, "
                f"{result.get('release_year')}, "
                f"{result.get('runtime_mins')}m) "
                f"ID: {result['title_id']}"
            )
