import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
# Add project root so 'src' is importable when running pytest from parent directory
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from src.api.utils.file_store import FileStore
from src.api.services.repositories import MemberRepo, ClaimsRepo, CoverageRepo, ProcedureRepo

DATA_DIR = ROOT / 'data'

store = FileStore(DATA_DIR)
member_repo = MemberRepo(store)
claims_repo = ClaimsRepo(store)
coverage_repo = CoverageRepo(store)
procedure_repo = ProcedureRepo(store)

def test_members_loaded():
    ms = member_repo.list_members()
    assert len(ms) >= 3
    assert ms[0].id.startswith('M-')

def test_claims_have_numeric_fields():
    cs = claims_repo.list_claims('M-1001')
    if not cs:
        assert False, 'No claims for member M-1001'
    c = cs[0]
    assert c.allowed_amount is not None
    assert c.paid_amount is not None
    assert c.patient_responsibility is not None

def test_procedure_search():
    res = procedure_repo.search_codes('D0120')
    assert any(p.code == 'D0120' for p in res)
