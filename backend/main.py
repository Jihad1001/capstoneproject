from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from search.search_engine import search_information

app = FastAPI(
    title="Evidence-Aware Multimodal AI Agent API",
    description="Backend API orchestration engine",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class AgentQueryRequest(BaseModel):
    query: str
    image_url: Optional[str] = None
    audio_url: Optional[str] = None

class EvidenceSource(BaseModel):
    title: str
    source_url: str
    credibility_score: float
    snippet: str

class VerificationResult(BaseModel):
    is_verified: bool
    confidence_score: float
    reasoning_summary: str
    evidences: List[EvidenceSource]

class ActionPlanStep(BaseModel):
    step_number: int
    action: str
    target_tool: str
    status: str

class AgentResponse(BaseModel):
    query: str
    discovery_data: Dict[str, Any]
    verification: VerificationResult
    action_plan: List[ActionPlanStep]

@app.get("/")
def read_root():
    return {"status": "Online", "system": "Evidence-Aware AI Agent"}

@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.post("/api/v1/agent/process", response_model=AgentResponse)
async def process_agent_workflow(request: AgentQueryRequest):
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    discovery_payload = search_information(request.query)

    mock_evidences = [
        EvidenceSource(
            title=f"Verified Record for: {request.query}",
            source_url="https://trusted-database.org/record/101",
            credibility_score=0.92,
            snippet="Cross-referenced evidence matching the primary search criteria."
        )
    ]

    verification_payload = VerificationResult(
        is_verified=True,
        confidence_score=0.89,
        reasoning_summary="Primary claims cross-checked against independent sources.",
        evidences=mock_evidences
    )

    action_plan_payload = [
        ActionPlanStep(step_number=1, action="Verify Data Credibility", target_tool="Verification Engine", status="Completed"),
        ActionPlanStep(step_number=2, action="Formulate Response Strategy", target_tool="Dual Reasoning Brain", status="In Progress"),
        ActionPlanStep(step_number=3, action="Execute User Goal", target_tool="Grounded Executor", status="Pending")
    ]

    return AgentResponse(
        query=request.query,
        discovery_data=discovery_payload,
        verification=verification_payload,
        action_plan=action_plan_payload
    )

@app.get("/api/v1/search")
async def search_endpoint(query: str = Query(..., description="Query string")):
    return search_information(query) 