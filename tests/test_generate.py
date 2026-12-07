"""Phase 5 generation tests (using mocked Groq client so tests run without a live key)."""

from types import SimpleNamespace

from src.generate import generate_recommendations


class _MockCompletions:
    def create(self, **kwargs):
        assert kwargs["temperature"] == 0.2
        assert kwargs["max_tokens"] == 500
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="1. Weekend (2019, Kannada) - Light friendship pick on Amazon Prime Video.")
                )
            ]
        )


class _MockGroq:
    def __init__(self):
        self.chat = SimpleNamespace(completions=_MockCompletions())


def test_generate_with_mock_groq():
    out = generate_recommendations(
        "Something light about friendship, Kannada or Hindi, under 2 hours",
        groq_client=_MockGroq(),
    )
    assert out["status"] == "ok"
    assert 1 <= len(out["results"]) <= 5
    assert "Weekend" in out["answer"]


def test_generate_no_match_skips_llm():
    out = generate_recommendations("Kannada comedy free to watch", groq_client=_MockGroq())
    assert out["status"] == "no_match"
    assert out["results"] == []
    assert "No titles matched" in out["answer"]
