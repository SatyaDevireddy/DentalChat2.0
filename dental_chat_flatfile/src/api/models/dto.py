from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class ChatRequest(BaseModel):
    memberId: str
    dependentId: Optional[str] = None
    query: str

class ChatResponse(BaseModel):
    text: str
    sources: List[str] = []
    fields: Optional[Dict[str, Any]] = None
    model: Optional[str] = None
    unverified: bool = False
