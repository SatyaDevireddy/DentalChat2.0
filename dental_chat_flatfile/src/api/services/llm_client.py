from __future__ import annotations
import httpx, logging, time
from typing import List, Dict, Any
from ..config import LM_STUDIO_ENDPOINT, LM_MODEL_NAME

class LlmClient:
    async def ask(self, system_prompt: str, user_prompt: str, context_chunks: List[Dict[str, Any]], timeout: int = 15) -> Dict[str, Any]:
        raise NotImplementedError

class LmStudioClient(LlmClient):
    def __init__(self, endpoint: str = LM_STUDIO_ENDPOINT, model: str = LM_MODEL_NAME):
        self.endpoint = endpoint
        self.model = model
        self._log = logging.getLogger("llm.lmstudio")

    async def ask(self, system_prompt: str, user_prompt: str, context_chunks: List[Dict[str, Any]], timeout: int = 15) -> Dict[str, Any]:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 512,
        }
        t0 = time.perf_counter()
        self._log.info("request", extra={"endpoint": self.endpoint, "model": self.model, "items": len(context_chunks)})
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(self.endpoint, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except Exception:
            self._log.exception("error", extra={"endpoint": self.endpoint})
            raise
        text = ""
        if "choices" in data and data["choices"]:
            choice = data["choices"][0]
            if "message" in choice:
                text = choice["message"].get("content", "")
            elif "text" in choice:
                text = choice.get("text", "")
        self._log.info("response", extra={"model": self.model, "duration_ms": int((time.perf_counter()-t0)*1000)})
        return {"text": text, "raw": data, "model": self.model}

class MockLlmClient(LlmClient):
    async def ask(self, system_prompt: str, user_prompt: str, context_chunks: List[Dict[str, Any]], timeout: int = 15) -> Dict[str, Any]:
        ids = [c.get("id") for c in context_chunks][:3]
        fields = {}
        for c in context_chunks:
            for k in ("allowed_amount","paid_amount","patient_responsibility"):
                if k in c.get("fields", {}):
                    fields[k] = c["fields"][k]
        text = f"Referenced sources: {', '.join(ids)}. Numeric fields included."
        return {"text": text, "raw": {"mock": True, "sources": ids, "fields": fields}, "model": "mock-llm"}
