from fastapi import APIRouter, Depends, Request
from ..models.dto import ChatRequest
from ..services.orchestrator import Orchestrator
from ..services.repositories import MemberRepo, ClaimsRepo, CoverageRepo, ProcedureRepo
from ..services.llm_client import LlmClient
from ..deps import (
    get_member_repo,
    get_claims_repo,
    get_coverage_repo,
    get_procedure_repo,
    get_llm_client,
)

router = APIRouter(prefix="/api/chat", tags=["chat"])

@router.post("/query")
async def chat(request: Request, req: ChatRequest, members: MemberRepo = Depends(get_member_repo), claims: ClaimsRepo = Depends(get_claims_repo), coverages: CoverageRepo = Depends(get_coverage_repo), procedures: ProcedureRepo = Depends(get_procedure_repo), llm: LlmClient = Depends(get_llm_client)):
    rid = getattr(request.state, "rid", None)
    orch = Orchestrator(members, claims, coverages, procedures, llm)
    resp = await orch.handle(req, rid=rid)
    return resp.dict()
