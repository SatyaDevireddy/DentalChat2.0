from fastapi import APIRouter, Depends
from ..services.repositories import MemberRepo
from ..deps import get_member_repo

router = APIRouter(prefix="/api/members", tags=["members"])

@router.get("/")
async def list_members(repo: MemberRepo = Depends(get_member_repo)):
    return [m.dict() for m in repo.list_members()]

@router.get("/{member_id}/dependents")
async def list_dependents(member_id: str, repo: MemberRepo = Depends(get_member_repo)):
    return [d.dict() for d in repo.get_dependents(member_id)]
