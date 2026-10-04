"""Verification engine.

Two independent signals:
  1. Source credibility - how trustworthy is the domain (per-domain JSON config)?
  2. Claim check        - does each snippet actually support / contradict the claim (LLM)?
A claim is only 'verified' when enough credible sources *support* it and none contradict it.
Without the claim check, the system never says 'verified'.
"""
from typing import Any, Dict, List
from urllib.parse import urlparse

from models import EvidenceSource, VerificationResult
from pipeline import llm


def _host(url: str) -> str:
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def score_source(url: str, domain_cfg: Dict[str, Any]) -> float:
    """Most specific matching trusted domain wins (dam.gov.bd beats gov.bd)."""
    host = _host(url)
    best, best_len = domain_cfg.get("default_source_score", 0.4), -1
    for d, score in domain_cfg["trusted_domains"].items():
        if (host == d or host.endswith("." + d)) and len(d) > best_len:
            best, best_len = score, len(d)
    return best


def decide(
    evidences: List[EvidenceSource], claim_check_performed: bool, domain_cfg: Dict[str, Any]
) -> VerificationResult:
    if not evidences:
        return VerificationResult(
            is_verified=False,
            verdict="insufficient",
            confidence_score=0.0,
            reasoning_summary="No evidence was found for this claim.",
            claim_check_performed=False,
            evidences=[],
        )

    sup = [e for e in evidences if e.stance == "supports"]
    con = [e for e in evidences if e.stance == "contradicts"]
    sup_w = sum(e.credibility_score for e in sup)
    con_w = sum(e.credibility_score for e in con)
    total_w = sum(e.credibility_score for e in evidences) or 1.0
    confidence = round(max(0.0, sup_w - con_w) / total_w, 2)

    min_sources = domain_cfg.get("min_supporting_sources", 2)
    min_cred = domain_cfg.get("min_support_credibility", 0.7)
    has_credible_support = any(e.credibility_score >= min_cred for e in sup)

    if not claim_check_performed:
        verdict = "insufficient"
        confidence = 0.0
        summary = (
            f"Found {len(evidences)} sources, but the claim check is unavailable, "
            "so only source credibility was evaluated. The claim is not verified."
        )
    elif con and con_w >= sup_w:
        verdict = "contradicted"
        summary = f"{len(con)} source(s) contradict the claim; {len(sup)} support it."
    elif con:
        verdict = "disputed"
        summary = f"Sources disagree: {len(sup)} support and {len(con)} contradict the claim."
    elif len(sup) >= min_sources and has_credible_support:
        verdict = "verified"
        summary = f"{len(sup)} of {len(evidences)} sources support the claim, including a high-credibility source."
    else:
        verdict = "insufficient"
        summary = (
            f"Only {len(sup)} of {len(evidences)} sources support the claim "
            f"(need at least {min_sources}, one of them highly credible)."
        )

    return VerificationResult(
        is_verified=verdict == "verified",
        verdict=verdict,
        confidence_score=confidence,
        reasoning_summary=summary,
        claim_check_performed=claim_check_performed,
        evidences=evidences,
    )


async def verify(
    claim: str, results: List[Dict[str, str]], domain_cfg: Dict[str, Any]
) -> VerificationResult:
    evidences = [
        EvidenceSource(
            title=r["title"],
            source_url=r["url"],
            credibility_score=score_source(r["url"], domain_cfg),
            snippet=r["snippet"],
        )
        for r in results
    ]
    stances = await llm.classify_stances(claim, [e.model_dump() for e in evidences], domain_cfg) if evidences else None
    performed = stances is not None
    for e, s in zip(evidences, stances or []):
        e.stance = s
    return decide(evidences, performed, domain_cfg)
