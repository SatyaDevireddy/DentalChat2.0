from fastapi import APIRouter, Depends
from typing import Optional
from ..services.repositories import ClaimsRepo
from ..deps import get_claims_repo

router = APIRouter(prefix="/api/members/{member_id}/claims", tags=["claims"])

@router.get("/")
async def list_claims(member_id: str, provider: Optional[str] = None, status: Optional[str] = None, repo: ClaimsRepo = Depends(get_claims_repo)):
    return [c.dict() for c in repo.list_claims(member_id, provider=provider, status=status)]

@router.get("/{claim_id}")
async def get_claim(member_id: str, claim_id: str, repo: ClaimsRepo = Depends(get_claims_repo)):
    c = repo.get_claim(member_id, claim_id)
    return c.dict() if c else {"detail": "Not found"}
