"""Phase 1: Load and clean the Movie Buddy Excel dataset."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_XLSX = ROOT / "data" / "movie_buddy_starter_3000.xlsx"
VALIDATED_XLSX = ROOT / "data" / "movie_buddy_starter_3000_validated.xlsx"
PROCESSED_DIR = ROOT / "data" / "processed"


def resolve_dataset_path() -> Path:
    """Return data/movie_buddy_starter_3000.xlsx if populated, else validated fallback."""
    if DEFAULT_XLSX.exists() and DEFAULT_XLSX.stat().st_size > 20_000:
        return DEFAULT_XLSX
    if VALIDATED_XLSX.exists() and VALIDATED_XLSX.stat().st_size > 20_000:
        return VALIDATED_XLSX
    raise FileNotFoundError(
        "No populated dataset found at data/movie_buddy_starter_3000.xlsx "
        "or data/movie_buddy_starter_3000_validated.xlsx"
    )


def _clean_str(val: Any, default: str = "") -> str:
    if pd.isna(val):
        return default
    s = str(val).strip()
    return s if s else default


def _clean_int(val: Any) -> int | None:
    if pd.isna(val):
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


def _clean_float(val: Any) -> float | None:
    if pd.isna(val):
        return None
    try:
        return round(float(val), 1)
    except (ValueError, TypeError):
        return None


def load_and_clean(xlsx_path: Path | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load Titles and Where to watch sheets, clean per Data dictionary, and save to data/processed/."""
    path = xlsx_path or resolve_dataset_path()
    titles_df = pd.read_excel(path, sheet_name="Titles")
    watch_df = pd.read_excel(path, sheet_name="Where to watch")

    # Deduplicate Titles by title_id
    titles_df = titles_df.drop_duplicates(subset=["title_id"]).copy()

    # Clean Where to watch
    watch_cleaned: list[dict[str, Any]] = []
    watch_by_id: dict[str, list[dict[str, str]]] = {}
    for _, row in watch_df.iterrows():
        tid = _clean_str(row.get("title_id"))
        platform = _clean_str(row.get("platform_group"))
        access_type = _clean_str(row.get("access_type"), "subscription").lower()
        checked_date = _clean_str(row.get("checked_date"), "Unknown")
        country = _clean_str(row.get("country"), "IN").upper()
        if not tid or not platform:
            continue
        entry = {
            "title_id": tid,
            "country": country,
            "platform_group": platform,
            "access_type": access_type,
            "checked_date": checked_date,
        }
        watch_cleaned.append(entry)
        watch_by_id.setdefault(tid, []).append(
            {
                "platform_group": platform,
                "access_type": access_type,
                "checked_date": checked_date,
            }
        )

    # Clean Titles and attach India watch options
    titles_cleaned: list[dict[str, Any]] = []
    for _, row in titles_df.iterrows():
        tid = _clean_str(row.get("title_id"))
        title = _clean_str(row.get("title"))
        overview = _clean_str(row.get("overview"))
        if not tid or not title or not overview:
            continue

        cert = _clean_str(row.get("certificate"), "Unknown")
        if cert == "":
            cert = "Unknown"

        watch_options = watch_by_id.get(tid, [])
        platforms = sorted({w["platform_group"] for w in watch_options})
        access_types = sorted({w["access_type"] for w in watch_options})

        titles_cleaned.append(
            {
                "title_id": tid,
                "title": title,
                "type": _clean_str(row.get("type"), "movie").lower(),
                "release_year": _clean_int(row.get("release_year")),
                "language": _clean_str(row.get("language"), "Unknown"),
                "runtime_mins": _clean_int(row.get("runtime_mins")),
                "seasons": _clean_int(row.get("seasons")),
                "rating": _clean_float(row.get("rating")),
                "certificate": cert,
                "genres": _clean_str(row.get("genres")),
                "tagline": _clean_str(row.get("tagline")),
                "overview": overview,
                "tmdb_id": _clean_int(row.get("tmdb_id")),
                "tmdb_url": _clean_str(row.get("tmdb_url")),
                "where_to_watch": watch_options,
                "platforms": platforms,
                "access_types": access_types,
                "is_free": "free" in access_types,
            }
        )

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    (PROCESSED_DIR / "titles_cleaned.json").write_text(
        json.dumps(titles_cleaned, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (PROCESSED_DIR / "where_to_watch_cleaned.json").write_text(
        json.dumps(watch_cleaned, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return titles_cleaned, watch_cleaned


if __name__ == "__main__":
    titles, watches = load_and_clean()
    print(f"Phase 1 complete: {len(titles)} cleaned titles, {len(watches)} watch rows saved to {PROCESSED_DIR}")
