"""Tests for Render-ready FastAPI server."""

from fastapi.testclient import TestClient

from src.app import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_index_serves_ui():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Movie Buddy" in resp.text


def test_recommend_empty_query():
    resp = client.post("/api/recommend", json={"query": "   "})
    assert resp.status_code == 400
