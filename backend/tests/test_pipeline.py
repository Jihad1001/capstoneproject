import asyncio
import sys
import types

# Stand-in for the real search module so tests run without it.
if "search.search_engine" not in sys.modules:
    try:
        import search.search_engine  # noqa: F401
    except ImportError:
        pkg = types.ModuleType("search")
        mod = types.ModuleType("search.search_engine")
        mod.search_information = lambda q: {"results": []}
        sys.modules["search"], sys.modules["search.search_engine"] = pkg, mod

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
from pipeline import discovery, llm, verification  # noqa: E402
from pipeline.domain_config import load_domain  # noqa: E402

AGRI = load_domain("agriculture")


def test_score_source_specific_and_safe():
    assert verification.score_source("https://www.dam.gov.bd/price", AGRI) == 0.95
    assert verification.score_source("https://some.gov.bd/x", AGRI) == 0.8
    assert verification.score_source("https://evildam.gov.bd.attacker.com/x", AGRI) == 0.4
    assert verification.score_source("https://random-blog.com", AGRI) == 0.4


def _results():
    return [
        {"title": "DAM", "url": "https://dam.gov.bd/a", "snippet": "rice 50 tk"},
        {"title": "BBS", "url": "https://bbs.gov.bd/b", "snippet": "rice 50 tk"},
        {"title": "Blog", "url": "https://blog.com/c", "snippet": "rice 90 tk"},
    ]


def _run_verify(stances, monkeypatch):
    async def fake(claim, evs, cfg):
        return stances

    monkeypatch.setattr(llm, "classify_stances", fake)
    return asyncio.run(verification.verify("rice price 50", _results(), AGRI))


def test_verified(monkeypatch):
    r = _run_verify(["supports", "supports", "insufficient"], monkeypatch)
    assert r.is_verified and r.verdict == "verified"


def test_contradicted(monkeypatch):
    r = _run_verify(["contradicts", "contradicts", "supports"], monkeypatch)
    assert not r.is_verified and r.verdict == "contradicted"


def test_insufficient(monkeypatch):
    r = _run_verify(["supports", "insufficient", "insufficient"], monkeypatch)
    assert not r.is_verified and r.verdict == "insufficient"


def test_never_verified_without_claim_check(monkeypatch):
    r = _run_verify(None, monkeypatch)
    assert not r.is_verified and r.confidence_score == 0.0 and not r.claim_check_performed


def test_different_queries_differ(monkeypatch):
    a = _run_verify(["supports", "supports", "supports"], monkeypatch)
    b = _run_verify(["contradicts", "insufficient", "insufficient"], monkeypatch)
    assert a.confidence_score != b.confidence_score


def test_normalize_results_variants():
    assert discovery.normalize_results({"results": [{"link": "http://a.com", "content": "x", "name": "A"}]})[0]["url"] == "http://a.com"
    assert discovery.normalize_results([{"url": "http://b.com"}])[0]["title"] == "http://b.com"
    assert discovery.normalize_results("garbage") == []


def test_api_end_to_end(monkeypatch):
    monkeypatch.setattr(discovery, "search_information", lambda q: {"results": [{"url": "https://dam.gov.bd/x", "title": "T", "snippet": "s"}]})
    c = TestClient(main.app)
    r = c.post("/api/v1/agent/process", json={"query": "rice price", "domain": "agriculture"})
    assert r.status_code == 200
    body = r.json()
    assert body["verification"]["is_verified"] is False  # no LLM key in tests -> honest
    assert body["action_plan"][0]["status"] == "Completed"
    assert body["disclaimer"]


def test_api_errors(monkeypatch):
    c = TestClient(main.app)
    assert c.post("/api/v1/agent/process", json={"query": "  "}).status_code == 400
    assert c.post("/api/v1/agent/process", json={"query": "x", "domain": "../etc"}).status_code == 400

    def boom(q):
        raise RuntimeError("down")

    monkeypatch.setattr(discovery, "search_information", boom)
    assert c.post("/api/v1/agent/process", json={"query": "x"}).status_code == 502
