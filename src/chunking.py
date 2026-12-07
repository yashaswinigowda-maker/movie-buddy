"""Phase 2: Build 1 cohesive document chunk per title with structured ChromaDB metadata."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
MAX_OVERVIEW_CHARS = 1200


def build_chunk(record: dict[str, Any]) -> dict[str, Any]:
    """Create 1 document chunk + structured metadata dict for a single title."""
    title = record["title"]
    typ = record["type"]
    lang = record["language"]
    year = record.get("release_year")
    genres = record.get("genres") or ""
    tagline = record.get("tagline") or ""
    overview = record["overview"]
    if len(overview) > MAX_OVERVIEW_CHARS:
        overview = overview[:MAX_OVERVIEW_CHARS].rsplit(" ", 1)[0] + "..."

    watch_summary = ", ".join(
        f"{w['platform_group']} ({w['access_type']}, checked {w['checked_date']})"
        for w in record.get("where_to_watch", [])
    )

    parts = [
        f"Title: {title} ({typ}, {lang}, {year or 'Unknown year'})",
        f"Genres: {genres}" if genres else "",
        f"Tagline: {tagline}" if tagline else "",
        f"Overview: {overview}",
        f"Where to watch in India: {watch_summary}" if watch_summary else "Where to watch in India: Not listed",
    ]
    text = "\n".join(p for p in parts if p)

    metadata = {
        "title_id": record["title_id"],
        "title": title,
        "type": typ,
        "release_year": year or 0,
        "language": lang,
        "runtime_mins": record.get("runtime_mins") or 0,
        "seasons": record.get("seasons") or 0,
        "rating": record.get("rating") or 0.0,
        "certificate": record.get("certificate") or "Unknown",
        "platforms": ", ".join(record.get("platforms", [])),
        "access_types": ", ".join(record.get("access_types", [])),
        "is_free": bool(record.get("is_free", False)),
        "checked_date": (
            record["where_to_watch"][0]["checked_date"] if record.get("where_to_watch") else "Unknown"
        ),
        "tmdb_url": record.get("tmdb_url") or "",
    }
    return {"id": record["title_id"], "text": text, "metadata": metadata}


def run_chunking() -> list[dict[str, Any]]:
    """Load cleaned titles from data/processed/ and write chunks.json."""
    titles_path = PROCESSED_DIR / "titles_cleaned.json"
    titles = json.loads(titles_path.read_text(encoding="utf-8"))
    chunks = [build_chunk(rec) for rec in titles]
    (PROCESSED_DIR / "chunks.json").write_text(
        json.dumps(chunks, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return chunks


if __name__ == "__main__":
    chunks = run_chunking()
    print(f"Phase 2 complete: {len(chunks)} chunks saved to {PROCESSED_DIR / 'chunks.json'}")
