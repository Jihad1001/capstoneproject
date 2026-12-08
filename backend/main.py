import logging
from typing import List

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from . import config

from .models import (
    ActionPlanStep,
    AgentQueryRequest,
    AgentResponse,
)

from .pipeline import multimodal, planner, verification

from .pipeline.discovery import DiscoveryError, discover

from .pipeline.domain_config import (
    UnknownDomain,
    available_domains,
    load_domain,
)

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="Sohoj Jibon AI - Evidence-Aware Multimodal Agent API",
    description="Backend API orchestration engine",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,  # explicit list, set via ALLOWED_ORIGINS in .env
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def _get_domain(name: str) -> dict:
    try:
        return load_domain(name)
    except UnknownDomain:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown domain '{name}'. Available: {', '.join(available_domains())}",
        )


@app.get("/")
def read_root():
    return {"status": "Online", "system": "Evidence-Aware AI Agent"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/api/v1/domains")
def list_domains():
    return {"domains": available_domains()}


@app.post("/api/v1/agent/process", response_model=AgentResponse)
async def process_agent_workflow(request: AgentQueryRequest):
    query = request.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    domain_cfg = _get_domain(request.domain)

    # Status below reflects what actually happened in this request, not fixed values.
    steps: List[ActionPlanStep] = []

    def log_step(action: str, tool: str, status: str) -> None:
        steps.append(ActionPlanStep(step_number=len(steps) + 1, action=action, target_tool=tool, status=status))

    # 1. Multimodal processing
    modal = await multimodal.process_inputs(request, domain_cfg)
    if request.image_url or request.audio_url:
        log_step("Convert image/audio input to text", "Multimodal Processor", "Completed" if modal.used else "Skipped")
    processed_query = modal.combine(query)

    # 2. Discovery
    try:
        raw, results = await discover(processed_query)
    except DiscoveryError as e:
        raise HTTPException(status_code=502, detail=str(e))
    log_step(f"Search for evidence ({len(results)} results)", "Discovery Engine", "Completed")

    # 3. Verification
    verified = await verification.verify(processed_query, results, domain_cfg)
    log_step(f"Verify claim against sources (verdict: {verified.verdict})", "Verification Engine", "Completed")

    # 4. Evidence-grounded action plan
    plan = await planner.build_plan(processed_query, verified, domain_cfg, start_step=len(steps) + 1)

    return AgentResponse(
        query=query,
        domain=request.domain,
        processed_query=processed_query,
        discovery_data=raw,
        verification=verified,
        action_plan=steps + plan,
        modality_notes=modal.notes,
        disclaimer=domain_cfg.get("disclaimer", ""),
    )


@app.get("/api/v1/search")
async def search_endpoint(query: str = Query(..., min_length=1, max_length=1000, description="Query string")):
    try:
        raw, results = await discover(query.strip())
    except DiscoveryError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"query": query, "results": results, "raw": raw}
