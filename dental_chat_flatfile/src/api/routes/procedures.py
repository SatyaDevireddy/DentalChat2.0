from fastapi import APIRouter, Depends
from typing import Optional
from ..services.repositories import ProcedureRepo
from ..deps import get_procedure_repo

router = APIRouter(prefix="/api/procedure-codes", tags=["procedures"])

@router.get("/")
async def search_codes(query: Optional[str] = None, repo: ProcedureRepo = Depends(get_procedure_repo)):
    q = query or ""
    return [p.dict() for p in repo.search_codes(q)]
