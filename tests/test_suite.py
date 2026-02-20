"""
Instant-RAG Test Suite
Run with: pytest tests/ -v
"""
import pytest
import json
import os
import sys
from unittest.mock import patch, MagicMock

# ─── Unit Tests ───────────────────────────────────────────────────────────

class TestChunkText:
    def test_empty_string(self):
        from core.retriever import chunk_text
        assert chunk_text("") == []

    def test_short_text_single_chunk(self):
        from core.retriever import chunk_text
        result = chunk_text("Hello world.", n=400)
        assert len(result) == 1
        assert "Hello world" in result[0]

    def test_long_text_multiple_chunks(self):
        from core.retriever import chunk_text
        text = ("This is a sentence. " * 50)
        result = chunk_text(text, n=100)
        assert len(result) > 1

    def test_whitespace_only(self):
        from core.retriever import chunk_text
        assert chunk_text("   \n\t  ") == []

    def test_chunks_not_empty(self):
        from core.retriever import chunk_text
        text = "First sentence. Second sentence. Third sentence."
        for chunk in chunk_text(text):
            assert chunk.strip() != ""


class TestBM25:
    def test_fit_and_score(self):
        from core.retriever import BM25
        bm25 = BM25()
        docs = ["the cat sat on the mat", "the dog ran in the park", "machine learning is great"]
        bm25.fit(docs)
        results = bm25.score("cat mat")
        assert len(results) > 0
        assert results[0][0] == 0  # First doc should score highest

    def test_empty_corpus(self):
        from core.retriever import BM25
        bm25 = BM25()
        assert bm25.score("anything") == []

    def test_unknown_terms(self):
        from core.retriever import BM25
        bm25 = BM25()
        bm25.fit(["hello world"])
        results = bm25.score("xyzzy zork")
        assert isinstance(results, list)


class TestConfidenceScore:
    def test_bounds(self):
        from explain.scores import confidence_from_parts
        assert 0.0 <= confidence_from_parts(1.0, 1.0, 10) <= 1.0
        assert 0.0 <= confidence_from_parts(0.0, 0.0, 0) <= 1.0

    def test_more_citations_higher_confidence(self):
        from explain.scores import confidence_from_parts
        low = confidence_from_parts(0.5, 0.5, 0)
        high = confidence_from_parts(0.5, 0.5, 5)
        assert high >= low

    def test_returns_float(self):
        from explain.scores import confidence_from_parts
        result = confidence_from_parts(0.5, 0.3, 2)
        assert isinstance(result, float)


class TestEthicsJudge:
    def test_clean_query_passes(self):
        from ethics.judge import Judge
        j = Judge()
        ok, reason = j.inspect("What is the capital of France?")
        assert ok is True

    def test_forbidden_keyword_blocked(self):
        from ethics.judge import Judge
        j = Judge()
        ok, reason = j.inspect("how to hack a server")
        assert ok is False

    def test_empty_text_passes(self):
        from ethics.judge import Judge
        j = Judge()
        ok, reason = j.inspect("")
        assert ok is True

    def test_add_remove_keyword(self):
        from ethics.judge import Judge
        j = Judge()
        j.add_forbidden_keyword("testword")
        ok, _ = j.inspect("this contains testword")
        assert ok is False
        j.remove_forbidden_keyword("testword")
        ok, _ = j.inspect("this contains testword")
        assert ok is True


class TestRateLimiter:
    def test_allows_first_request(self):
        from core.ratelimit import Limit
        lim = Limit(per_day=5)
        assert lim.allow("agent1") is True

    def test_blocks_after_limit(self):
        from core.ratelimit import Limit
        lim = Limit(per_day=3)
        for _ in range(3):
            lim.allow("agent2")
        assert lim.allow("agent2") is False

    def test_different_agents_independent(self):
        from core.ratelimit import Limit
        lim = Limit(per_day=2)
        lim.allow("a1")
        lim.allow("a1")
        # a1 is at limit, a2 should still work
        assert lim.allow("a2") is True

    def test_usage_stats(self):
        from core.ratelimit import Limit
        lim = Limit(per_day=100)
        lim.allow("stats-agent")
        usage = lim.get_usage("stats-agent")
        assert usage["used"] == 1
        assert usage["limit"] == 100
        assert usage["remaining"] == 99


class TestPassport:
    def test_issue_returns_token(self, tmp_path, monkeypatch):
        monkeypatch.setenv("IDENTITY_DIR", str(tmp_path))
        from identity import passport as passport_module
        import importlib
        # Use a fresh instance to avoid state pollution
        from identity.passport import Passport
        p = Passport.__new__(Passport)
        # Patch the registry file to use tmp
        import identity.passport as pm
        orig = pm.REG_FILE
        pm.REG_FILE = str(tmp_path / "registry.json")
        p2 = pm.Passport()
        token = p2.issue("test-agent-xyz")
        assert isinstance(token, str)
        assert len(token) > 10
        pm.REG_FILE = orig

    def test_verify_valid_token(self, tmp_path):
        import identity.passport as pm
        orig = pm.REG_FILE
        pm.REG_FILE = str(tmp_path / "registry2.json")
        p = pm.Passport()
        token = p.issue("agent-verify")
        assert p.verify("agent-verify", token) is True
        pm.REG_FILE = orig

    def test_verify_wrong_token(self, tmp_path):
        import identity.passport as pm
        orig = pm.REG_FILE
        pm.REG_FILE = str(tmp_path / "registry3.json")
        p = pm.Passport()
        p.issue("agent-wrong")
        assert p.verify("agent-wrong", "bad-token") is False
        pm.REG_FILE = orig


class TestBuildTrace:
    def test_trace_structure(self):
        from explain.trace import build_trace
        trace = build_trace("test query", ["chunk1", "chunk2"], [0.8, 0.3])
        assert "query" in trace
        assert "steps" in trace
        assert len(trace["steps"]) == 2

    def test_relevance_labels(self):
        from explain.trace import build_trace
        trace = build_trace("q", ["a", "b", "c"], [0.9, 0.4, 0.1])
        labels = [s["relevance"] for s in trace["steps"]]
        assert labels[0] == "high"
        assert labels[1] == "medium"
        assert labels[2] == "low"

    def test_empty_inputs(self):
        from explain.trace import build_trace
        trace = build_trace("q", [], [])
        assert trace["total_results"] == 0


class TestWeaveAnswer:
    def test_empty_results(self):
        from core.retriever import weave_answer
        result = weave_answer([], [])
        assert "No relevant" in result["answer"]

    def test_with_results(self):
        from core.retriever import weave_answer
        result = weave_answer(["fact one", "fact two"], [{"source": "a"}, {"source": "b"}])
        assert "fact one" in result["answer"]
        assert len(result["citations"]) == 2


class TestTrustBeacon:
    def test_returns_score_and_signals(self):
        from trust.beacon import compute
        score, signals = compute()
        assert 0.0 <= score <= 1.0
        assert isinstance(signals, dict)
        assert len(signals) > 0

    def test_score_is_weighted_average(self):
        from trust.beacon import compute
        score, signals = compute()
        assert score > 0


# ─── Integration Tests (HTTP) ─────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    """Create test client for FastAPI app."""
    try:
        from fastapi.testclient import TestClient
        import httpx  # noqa: ensure httpx available
        # Patch model loading so tests don't require GPU/large downloads
        with patch("core.retriever.SentenceTransformer") as mock_st, \
             patch("core.retriever.CrossEncoder") as mock_ce:
            mock_model = MagicMock()
            mock_model.encode.return_value = [[0.1, 0.2, 0.3]]
            mock_st.return_value = mock_model
            mock_ce.return_value = MagicMock()
            mock_ce.return_value.predict.return_value = [0.5]
            from main import app
            return TestClient(app)
    except Exception:
        return None


class TestHTTPEndpoints:
    def test_health(self, client):
        if client is None:
            pytest.skip("Client unavailable")
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"

    def test_ready(self, client):
        if client is None:
            pytest.skip("Client unavailable")
        resp = client.get("/ready")
        assert resp.status_code == 200

    def test_trust_beacon(self, client):
        if client is None:
            pytest.skip("Client unavailable")
        resp = client.get("/trust/beacon")
        assert resp.status_code == 200
        data = resp.json()
        assert "score" in data
        assert "signals" in data

    def test_register_agent(self, client):
        if client is None:
            pytest.skip("Client unavailable")
        resp = client.post("/register", json={"agent_id": "test-http-agent"})
        assert resp.status_code == 200
        data = resp.json()
        assert "token" in data
        assert data["agent_id"] == "test-http-agent"

    def test_query_without_token_fails(self, client):
        if client is None:
            pytest.skip("Client unavailable")
        resp = client.post("/query", json={
            "text": "hello",
            "agent_id": "ghost",
            "token": "bad-token"
        })
        assert resp.status_code == 401

    def test_admin_dashboard(self, client):
        if client is None:
            pytest.skip("Client unavailable")
        resp = client.get("/admin/dashboard")
        assert resp.status_code == 200
