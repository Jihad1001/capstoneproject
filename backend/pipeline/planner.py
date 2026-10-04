"""Action planner: LLM plan grounded in the verified evidence, with an honest fallback.

The step status is decided by code from the verdict, never by the LLM or hardcoded.
"""
from typing import Any, Dict, List

from models import ActionPlanStep, VerificationResult
from pipeline import llm


def _language(text: str) -> str:
    return "Bangla" if any("ঀ" <= c <= "৿" for c in text) else "English"


def _fallback(verification: VerificationResult, domain_cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    urls = [e.source_url for e in verification.evidences if e.stance == "supports"][:3]
    if verification.is_verified:
        return [
            {"action": "Read the supporting sources listed with this answer.", "target_tool": "Sources", "evidence_urls": urls},
            {"action": "Confirm the details with the relevant local office before acting.", "target_tool": "Manual check", "evidence_urls": []},
        ]
    official = ", ".join(list(domain_cfg["trusted_domains"])[:3])
    return [
        {
            "action": f"Treat this claim as unverified. Check an official source (for example {official}) before acting.",
            "target_tool": "Manual check",
            "evidence_urls": [],
        }
    ]


async def build_plan(
    claim: str,
    verification: VerificationResult,
    domain_cfg: Dict[str, Any],
    start_step: int,
) -> List[ActionPlanStep]:
    valid_urls = {e.source_url for e in verification.evidences}
    raw = await llm.generate_plan(
        claim,
        verification.verdict,
        [e.model_dump() for e in verification.evidences],
        domain_cfg,
        _language(claim),
    )
    items: List[Dict[str, Any]] = []
    for it in (raw or [])[:5]:
        if isinstance(it, dict) and str(it.get("action", "")).strip():
            items.append(it)
    if not items:
        items = _fallback(verification, domain_cfg)

    status = "Recommended" if verification.is_verified else "Needs Review"
    steps = []
    for i, it in enumerate(items):
        urls = [u for u in it.get("evidence_urls", []) if isinstance(u, str) and u in valid_urls]
        steps.append(
            ActionPlanStep(
                step_number=start_step + i,
                action=str(it["action"]).strip(),
                target_tool=str(it.get("target_tool") or "Advisor").strip(),
                status=status,
                evidence_urls=urls,
            )
        )
    return steps
