from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

Stance = Literal["supports", "contradicts", "insufficient"]
Verdict = Literal["verified", "contradicted", "disputed", "insufficient"]


class AgentQueryRequest(BaseModel):
    query: str = Field(..., max_length=1000)
    domain: str = "agriculture"
    image_url: Optional[str] = None
    audio_url: Optional[str] = None


class EvidenceSource(BaseModel):
    title: str
    source_url: str
    credibility_score: float
    snippet: str
    stance: Stance = "insufficient"


class VerificationResult(BaseModel):
    is_verified: bool
    verdict: Verdict = "insufficient"
    confidence_score: float
    reasoning_summary: str
    claim_check_performed: bool = False
    evidences: List[EvidenceSource]


class ActionPlanStep(BaseModel):
    step_number: int
    action: str
    target_tool: str
    status: str
    evidence_urls: List[str] = []


class AgentResponse(BaseModel):
    query: str
    domain: str
    processed_query: str
    discovery_data: Dict[str, Any]
    verification: VerificationResult
    action_plan: List[ActionPlanStep]
    modality_notes: List[str] = []
    disclaimer: str = ""
