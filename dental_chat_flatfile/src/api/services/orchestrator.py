from __future__ import annotations
from typing import Dict, Any, List
import logging, time
from ..utils.logging_utils import with_rid
from ..models.dto import ChatRequest, ChatResponse
from ..services.repositories import MemberRepo, ClaimsRepo, CoverageRepo, ProcedureRepo
from ..services.llm_client import LlmClient

SYSTEM_PROMPT = (
    "You are an assistant for a dental insurance plan. Use only facts provided in CONTEXT entries. Always cite source IDs from CONTEXT in your answer. For numeric questions, do not invent numbers; authoritative numeric values will be provided under 'fields' in the CONTEXT. If an answer cannot be confirmed from CONTEXT, respond: 'I cannot confirm that from available records; please check the claim details or contact support.' Keep answers concise and include sources[]."
)

class Orchestrator:
    def __init__(self, members: MemberRepo, claims: ClaimsRepo, coverages: CoverageRepo, procedures: ProcedureRepo, llm: LlmClient):
        self.members = members
        self.claims = claims
        self.coverages = coverages
        self.procedures = procedures
        self.llm = llm

    def _detect_intent(self, q: str) -> str:
        ql = q.lower()
        if any(k in ql for k in ["claim", "paid", "denied", "pending", "allowed", "responsibility", "eob"]):
            return "claim"
        if any(k in ql for k in ["coverage", "covered", "benefit", "waiting", "annual", "max"]):
            return "coverage"
        if any(k in ql for k in ["code", "procedure", "cdt", "d0120", "d1110", "crown", "filling"]):
            return "procedure"
        if any(k in ql for k in ["estimate", "how much", "cost", "copay", "coinsurance"]):
            return "estimate"
        return "general"

    async def handle(self, req: ChatRequest, rid: str | None = None) -> ChatResponse:
        base_logger = logging.getLogger("orch")
        logger = with_rid(base_logger, rid) if rid else base_logger
        t0 = time.perf_counter()
        member = self.members.get_member(req.memberId)
        if not member:
            logger.warning("member.not_found", extra={"items": 0})
            return ChatResponse(text="Unknown member.", sources=[], fields=None, unverified=True)
        if req.dependentId:
            deps = self.members.get_dependents(req.memberId)
            if not any(d.id == req.dependentId for d in deps):
                logger.warning("dependent.invalid", extra={"items": 0})
                return ChatResponse(text="Dependent does not belong to member.", sources=[], fields=None, unverified=True)

        intent = self._detect_intent(req.query)
        logger.info("intent.detected", extra={"intent": intent})

        chunks: List[Dict[str, Any]] = []
        fields: Dict[str, Any] = {}
        sources: List[str] = []

        if intent == "claim":
            cl = self.claims.list_claims(req.memberId)[:3]
            for c in cl:
                src_id = f"claim:{c.id}"
                sources.append(src_id)
                f = {
                    "allowed_amount": c.allowed_amount,
                    "paid_amount": c.paid_amount,
                    "patient_responsibility": c.patient_responsibility,
                }
                for k, v in f.items():
                    if v is not None:
                        fields[k] = v
                chunks.append({"id": src_id, "type": "claim", "snippet": c.eob_snippet or f"Claim {c.id} at {c.provider} on {c.date_of_service}", "fields": f})
        elif intent == "coverage":
            covs = self.coverages.get_coverages(req.memberId)[:3]
            for cov in covs:
                src_id = f"coverage:{cov.id}"
                sources.append(src_id)
                annual_max = None
                for r in cov.rules:
                    if r.annual_max is not None:
                        annual_max = r.annual_max
                        break
                if annual_max is not None:
                    fields["annual_max"] = annual_max
                chunks.append({"id": src_id, "type": "coverage", "snippet": f"{cov.plan_name} coverage", "fields": {"annual_max": annual_max} if annual_max is not None else {}})
        elif intent == "procedure":
            procs = self.procedures.search_codes(req.query)[:3]
            for p in procs:
                src_id = f"proc:{p.code}"
                sources.append(src_id)
                chunks.append({"id": src_id, "type": "procedure", "snippet": f"{p.code} {p.short_description}", "fields": {}})
        else:
            cl = self.claims.list_claims(req.memberId)[:2]
            for c in cl:
                src_id = f"claim:{c.id}"
                sources.append(src_id)
                f = {
                    "allowed_amount": c.allowed_amount,
                    "paid_amount": c.paid_amount,
                    "patient_responsibility": c.patient_responsibility,
                }
                for k, v in f.items():
                    if v is not None:
                        fields[k] = v
                chunks.append({"id": src_id, "type": "claim", "snippet": c.eob_snippet or f"Claim {c.id}", "fields": f})
            cov = self.coverages.find_applicable_coverage(req.memberId, "", None)
            if cov:
                src_id = f"coverage:{cov.id}"
                sources.append(src_id)
                chunks.append({"id": src_id, "type": "coverage", "snippet": f"{cov.plan_name}", "fields": {}})

        def chunk_to_text(c: Dict[str, Any]) -> str:
            f = c.get("fields", {})
            ftxt = ", ".join([f"{k}={v}" for k, v in f.items()]) if f else ""
            return f"ID={c['id']} TYPE={c['type']} SNIPPET={c['snippet']} FIELDS: {ftxt}"
        user_prompt = "USER_QUERY: " + req.query + "\n\nCONTEXT:\n" + "\n".join(chunk_to_text(c) for c in chunks)

        logger.info("llm.ask", extra={"intent": intent, "items": len(chunks)})
        llm_res = await self.llm.ask(SYSTEM_PROMPT, user_prompt, chunks, timeout=15)
        t_llm = time.perf_counter()
        logger.info("llm.response", extra={"model": llm_res.get("model"), "items": len(chunks), "duration_ms": int((t_llm - t0) * 1000)})
        text = (llm_res.get("text") or "").strip()
        if len(text) > 1000:
            text = text[:1000] + "…"

        unverified = False
        if not sources:
            unverified = True

        resp = ChatResponse(
            text=text if text else "I cannot confirm that from available records; please check the claim details or contact support.",
            sources=sources,
            fields=fields if fields else None,
            model=llm_res.get("model"),
            unverified=unverified,
        )
        logger.info("chat.handle.complete", extra={"intent": intent, "items": len(chunks), "duration_ms": int((time.perf_counter() - t0) * 1000)})
        return resp
