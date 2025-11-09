from __future__ import annotations
from fastapi import Depends
from .config import DATA_DIR, LLM_USE_MOCK
from .utils.file_store import FileStore
from .services.repositories import MemberRepo, ClaimsRepo, CoverageRepo, ProcedureRepo
from .services.llm_client import LmStudioClient, MockLlmClient, LlmClient

_store_singleton: FileStore | None = None

def get_store() -> FileStore:
    global _store_singleton
    if _store_singleton is None:
        _store_singleton = FileStore(DATA_DIR)
    return _store_singleton

def get_member_repo(store: FileStore = Depends(get_store)) -> MemberRepo:
    return MemberRepo(store)

def get_claims_repo(store: FileStore = Depends(get_store)) -> ClaimsRepo:
    return ClaimsRepo(store)

def get_coverage_repo(store: FileStore = Depends(get_store)) -> CoverageRepo:
    return CoverageRepo(store)

def get_procedure_repo(store: FileStore = Depends(get_store)) -> ProcedureRepo:
    return ProcedureRepo(store)

def get_llm_client() -> LlmClient:
    if LLM_USE_MOCK:
        return MockLlmClient()
    return LmStudioClient()
