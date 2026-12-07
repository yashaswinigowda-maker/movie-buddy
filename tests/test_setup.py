"""Phase 0 setup smoke tests."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_required_directories_exist():
    for folder in ("src", "tests", "data", "docs", "chroma_db"):
        assert (ROOT / folder).is_dir(), f"Missing directory: {folder}"


def test_gitignore_hides_env():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    lines = [line.strip() for line in gitignore.splitlines()]
    assert ".env" in lines, ".env must be listed in .gitignore"


def test_core_packages_importable():
    for pkg in ("openpyxl", "fastembed", "chromadb", "groq", "dotenv", "streamlit"):
        assert importlib.util.find_spec(pkg) is not None, f"Missing package: {pkg}"


def test_no_heavy_ml_packages():
    for heavy_pkg in ("torch", "sentence_transformers"):
        assert importlib.util.find_spec(heavy_pkg) is None, (
            f"{heavy_pkg} must not be installed (exceeds free hosting limits)"
        )
