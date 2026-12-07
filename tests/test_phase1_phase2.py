"""Verification tests for Phase 1 (ingest) and Phase 2 (chunking)."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"


def test_phase1_processed_files_exist():
    assert (PROCESSED_DIR / "titles_cleaned.json").is_file()
    assert (PROCESSED_DIR / "where_to_watch_cleaned.json").is_file()
    titles = json.loads((PROCESSED_DIR / "titles_cleaned.json").read_text(encoding="utf-8"))
    assert len(titles) == 3000
    assert all(t["certificate"] != "" for t in titles)


def test_phase2_chunks_match_titles():
    assert (PROCESSED_DIR / "chunks.json").is_file()
    titles = json.loads((PROCESSED_DIR / "titles_cleaned.json").read_text(encoding="utf-8"))
    chunks = json.loads((PROCESSED_DIR / "chunks.json").read_text(encoding="utf-8"))
    assert len(chunks) == len(titles)
    assert all("text" in c and "metadata" in c and "id" in c for c in chunks)
