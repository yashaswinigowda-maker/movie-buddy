"""Phase 4 retrieval tests."""

from src.retrieve import retrieve


def test_multifilter_query_returns_top_5():
    out = retrieve("Something light about friendship, Kannada or Hindi, under 2 hours", n_results=5)
    assert out["status"] == "ok"
    assert 1 <= len(out["results"]) <= 5
    for r in out["results"]:
        assert r["language"] in ("Kannada", "Hindi")
        assert 0 < r["runtime_mins"] <= 120


def test_more_like_excludes_anchor():
    out = retrieve("More like Yajamana", n_results=5)
    assert out["status"] == "ok"
    assert len(out["results"]) == 5
    assert all(r["title"] != "Yajamana" for r in out["results"])


def test_no_match_reports_explicitly():
    out = retrieve("Kannada comedy free to watch", n_results=5)
    assert out["status"] == "no_match"
    assert out["results"] == []
    assert "No titles matched" in out["message"]
