import sys, pathlib, asyncio
ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from src.api.utils.file_store import FileStore
from src.api.services.repositories import MemberRepo, ClaimsRepo, CoverageRepo, ProcedureRepo
from src.api.services.llm_client import MockLlmClient
from src.api.services.orchestrator import Orchestrator
from src.api.models.dto import ChatRequest

DATA_DIR = ROOT / 'data'

async def run_chat():
    store = FileStore(DATA_DIR)
    orch = Orchestrator(
        members=MemberRepo(store),
        claims=ClaimsRepo(store),
        coverages=CoverageRepo(store),
        procedures=ProcedureRepo(store),
        llm=MockLlmClient(),
    )
    req = ChatRequest(memberId='M-1001', query='Was my claim paid?')
    resp = await orch.handle(req)
    return resp

def test_orchestrator_claim_flow():
    resp = asyncio.run(run_chat())
    assert resp.fields is not None
    assert 'allowed_amount' in resp.fields
    assert resp.sources
    assert resp.unverified is False
