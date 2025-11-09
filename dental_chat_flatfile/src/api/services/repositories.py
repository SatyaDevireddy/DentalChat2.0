from __future__ import annotations
from typing import List, Optional
import logging, time
from datetime import date, datetime
from ..utils.file_store import FileStore
from ..models.domain import Member, Dependent, Claim, ClaimItem, Coverage, CoverageRule, ProcedureCode


def _parse_date(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s).date()
    except Exception:
        try:
            return datetime.strptime(s, "%Y-%m-%d").date()
        except Exception:
            return None


def _to_claim(obj: dict) -> Claim:
    items = [ClaimItem(**it) for it in obj.get("items", [])]
    return Claim(
        id=str(obj.get("id")),
        member_id=str(obj.get("member_id")),
        dependent_id=obj.get("dependent_id"),
        provider=obj.get("provider"),
        date_of_service=_parse_date(obj.get("date_of_service")),
        items=items,
        allowed_amount=obj.get("allowed_amount"),
        paid_amount=obj.get("paid_amount"),
        patient_responsibility=obj.get("patient_responsibility"),
        status=obj.get("status"),
        eob_snippet=obj.get("eob_snippet"),
        eob_file=obj.get("eob_file"),
    )


class MemberRepo:
    def __init__(self, store: FileStore):
        self.store = store
        self._log = logging.getLogger("repo.members")

    def list_members(self) -> List[Member]:
        t0 = time.perf_counter()
        res = [Member(**m) for m in self.store.list("members")]
        self._log.debug("list_members", extra={"items": len(res), "duration_ms": int((time.perf_counter()-t0)*1000)})
        return res

    def get_member(self, member_id: str) -> Optional[Member]:
        obj = self.store.get_by_id("members", member_id)
        if obj:
            self._log.debug("get_member.hit", extra={"items": 1})
            return Member(**obj)
        self._log.debug("get_member.miss", extra={"items": 0})
        return None

    def get_dependents(self, member_id: str) -> List[Dependent]:
        deps = self.store.query("dependents", lambda d: str(d.get("member_id")) == str(member_id))
        res = [Dependent(**d) for d in deps]
        self._log.debug("get_dependents", extra={"items": len(res)})
        return res


class ClaimsRepo:
    def __init__(self, store: FileStore):
        self.store = store
        self._log = logging.getLogger("repo.claims")

    def list_claims(self, member_id: str, provider: Optional[str] = None, status: Optional[str] = None) -> List[Claim]:
        def pred(c: dict) -> bool:
            if str(c.get("member_id")) != str(member_id):
                return False
            if provider and provider.lower() not in str(c.get("provider", "")).lower():
                return False
            if status and str(c.get("status", "")).lower() != status.lower():
                return False
            return True
        t0 = time.perf_counter()
        res = [_to_claim(c) for c in self.store.query("claims", pred)]
        self._log.debug("list_claims", extra={"items": len(res), "duration_ms": int((time.perf_counter()-t0)*1000)})
        return res

    def get_claim(self, member_id: str, claim_id: str) -> Optional[Claim]:
        obj = self.store.get_by_id("claims", claim_id)
        if not obj or str(obj.get("member_id")) != str(member_id):
            return None
        self._log.debug("get_claim.hit", extra={"items": 1})
        return _to_claim(obj)

    def query_claims_by_date_or_provider(self, member_id: str, date_str: Optional[str] = None, provider: Optional[str] = None) -> List[Claim]:
        d = _parse_date(date_str) if date_str else None
        def pred(c: dict) -> bool:
            if str(c.get("member_id")) != str(member_id):
                return False
            ok = False
            if d:
                if _parse_date(c.get("date_of_service")) == d:
                    ok = True
            if provider:
                if provider.lower() in str(c.get("provider", "")).lower():
                    ok = True
            return ok
        res = [_to_claim(c) for c in self.store.query("claims", pred)]
        self._log.debug("query_claims_by_date_or_provider", extra={"items": len(res)})
        return res


class CoverageRepo:
    def __init__(self, store: FileStore):
        self.store = store
        self._log = logging.getLogger("repo.coverages")

    def get_coverages(self, member_id: str) -> List[Coverage]:
        def to_cov(co: dict) -> Coverage:
            rules = []
            for r in co.get("rules", []):
                rules.append(CoverageRule(
                    effective_date=_parse_date(r.get("effective_date")),
                    limits=r.get("limits"),
                    waiting_period_days=r.get("waiting_periods", r.get("waiting_period_days")),
                    age_limits=r.get("age_limits"),
                    annual_max=r.get("annual_max"),
                ))
            return Coverage(
                id=str(co.get("id")),
                plan_name=co.get("plan_name"),
                member_id=co.get("member_id"),
                rules=rules,
            )
        covs = self.store.query("coverages", lambda c: (c.get("member_id") is None) or str(c.get("member_id")) == str(member_id))
        res = [to_cov(c) for c in covs]
        self._log.debug("get_coverages", extra={"items": len(res)})
        return res

    def find_applicable_coverage(self, member_id: str, procedure_code: str, dt: Optional[str]) -> Optional[Coverage]:
        # Simplified: return first coverage for member or default plan
        covs = self.get_coverages(member_id)
        if covs:
            self._log.debug("find_applicable_coverage.hit", extra={"items": 1})
            return covs[0]
        self._log.debug("find_applicable_coverage.miss", extra={"items": 0})
        return None


class ProcedureRepo:
    def __init__(self, store: FileStore):
        self.store = store
        self._log = logging.getLogger("repo.procedures")

    def search_codes(self, query: str) -> List[ProcedureCode]:
        q = query.lower()
        entries = self.store.list("procedure_codes")
        res = []
        for e in entries:
            if q in str(e.get("code", "")).lower() or q in str(e.get("short_description", "")).lower() or q in str(e.get("long_description", "")).lower():
                res.append(ProcedureCode(**e))
        trimmed = res[:25]
        self._log.debug("search_codes", extra={"items": len(trimmed)})
        return trimmed
