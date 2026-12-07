"""Render-ready FastAPI server for Movie Buddy."""

from __future__ import annotations

from pathlib import Path
from dotenv import load_dotenv

# Find project root and load environment variables
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from src.generate import generate_recommendations

ROOT = Path(__file__).resolve().parent.parent
UI_PATH = ROOT / "ui" / "index.html"

app = FastAPI(title="Movie Buddy", docs_url=None, redoc_url=None)


class RecommendRequest(BaseModel):
    query: str


@app.get("/health")
def health() -> dict[str, str]:
    """Lightweight health check for Render (does not load embedding model)."""
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    """Serve the Movie Buddy single-page UI."""
    return HTMLResponse(content=UI_PATH.read_text(encoding="utf-8"))


@app.post("/api/recommend")
def recommend(req: RecommendRequest) -> JSONResponse:
    """Run hybrid retrieval + Groq generation (lazy-loads FastEmbed on first request)."""
    query = req.query.strip()
    if not query:
        return JSONResponse(
            status_code=400,
            content={"status": "error", "answer": "Please enter a movie or series vibe.", "results": []},
        )
    out = generate_recommendations(query)
    return JSONResponse(content=out)
