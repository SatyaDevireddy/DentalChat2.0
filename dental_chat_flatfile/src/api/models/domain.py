from pydantic import BaseModel
from typing import List, Optional
from datetime import date

class Member(BaseModel):
    id: str
    name: str
    dob: Optional[date]

class Dependent(BaseModel):
    id: str
    member_id: str
    name: str
    relationship: Optional[str]
    dob: Optional[date]

class ClaimItem(BaseModel):
    code: str
    description: Optional[str]
    quantity: Optional[int]
    amount: Optional[float]

class Claim(BaseModel):
    id: str
    member_id: str
    dependent_id: Optional[str] = None
    provider: Optional[str]
    date_of_service: Optional[date]
    items: List[ClaimItem] = []
    allowed_amount: Optional[float]
    paid_amount: Optional[float]
    patient_responsibility: Optional[float]
    status: Optional[str]
    eob_snippet: Optional[str]
    eob_file: Optional[str]

class CoverageRule(BaseModel):
    effective_date: Optional[date]
    limits: Optional[dict]
    waiting_period_days: Optional[int]
    age_limits: Optional[dict]
    annual_max: Optional[float]

class Coverage(BaseModel):
    id: str
    plan_name: str
    member_id: Optional[str] = None
    rules: List[CoverageRule] = []

class ProcedureCode(BaseModel):
    code: str
    short_description: Optional[str]
    long_description: Optional[str]
    typical_coverage_notes: Optional[str]
