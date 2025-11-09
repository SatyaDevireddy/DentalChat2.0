"""Seeder script to generate synthetic JSON data for the MVP.
Idempotent: overwrites existing files atomically.
Run: python src/seeder/seed.py
"""
from pathlib import Path
import random
import json
import sys
from datetime import date, timedelta
from typing import List

# Ensure project root (dental_chat_flatfile) is on sys.path so 'src' can be imported when running seeder from this dir
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DATA = PROJECT_ROOT / "data"
EOBS = DATA / "eobs"
DATA.mkdir(parents=True, exist_ok=True)
EOBS.mkdir(parents=True, exist_ok=True)

from src.api.utils.atomic_write import atomic_write  # type: ignore

random.seed(42)

def write(name: str, obj):
    atomic_write(DATA / f"{name}.json", json.dumps(obj, indent=2))

def gen_members():
    return [
        {"id": "M-1001", "name": "Alice Primary", "dob": "1985-03-12"},
        {"id": "M-1002", "name": "Bob Holder", "dob": "1978-07-01"},
        {"id": "M-1003", "name": "Carol Subscriber", "dob": "1990-11-22"},
    ]

def gen_dependents():
    return [
        {"id": "D-2001", "member_id": "M-1001", "name": "Tim Child", "relationship": "child", "dob": "2015-01-05"},
        {"id": "D-2002", "member_id": "M-1001", "name": "Tia Child", "relationship": "child", "dob": "2017-04-18"},
        {"id": "D-2003", "member_id": "M-1002", "name": "Sam Spouse", "relationship": "spouse", "dob": "1980-09-09"},
    ]

PROCEDURE_CODES = [
    ("D0120", "Periodic oral eval"),
    ("D1110", "Prophylaxis adult"),
    ("D1120", "Prophylaxis child"),
    ("D2750", "Crown porcelain fused"),
    ("D3330", "Endodontic molar"),
    ("D4341", "Perio scaling root planing"),
    ("D4381", "Localized delivery antimicrobial"),
    ("D2740", "Crown porcelain ceramic"),
    ("D2391", "Resin posterior 1 surface"),
    ("D2392", "Resin posterior 2 surface"),
    ("D2393", "Resin posterior 3 surface"),
    ("D1351", "Sealant per tooth"),
    ("D1206", "Topical fluoride varnish"),
    ("D8080", "Comprehensive ortho treatment"),
    ("D0150", "Comprehensive oral eval"),
]

def gen_procedure_codes():
    out = []
    for code, short in PROCEDURE_CODES:
        out.append({
            "code": code,
            "short_description": short,
            "long_description": short + " long description.",
            "typical_coverage_notes": "Typical coverage varies by plan.",
        })
    return out

def gen_coverages():
    rules = [
        {
            "effective_date": str(date.today() - timedelta(days=200)),
            "limits": {"D0120": "2 per year"},
            "waiting_periods": 0,
            "age_limits": {"D1120": "<=14"},
            "annual_max": 1500.0,
        }
    ]
    return [
        {"id": "COV-1", "plan_name": "Standard Dental", "member_id": None, "rules": rules},
        {"id": "COV-2", "plan_name": "Enhanced Dental", "member_id": "M-1002", "rules": rules},
    ]

def gen_claims() -> List[dict]:
    claims = []
    statuses = ["paid", "denied", "pending"]
    providers = ["Bright Smiles Dental", "Family Dental Care", "Downtown Endodontics"]
    m_ids = ["M-1001", "M-1002", "M-1003"]
    dep_map = {"M-1001": ["D-2001", "D-2002"], "M-1002": ["D-2003"], "M-1003": []}
    for i in range(10):
        mid = random.choice(m_ids)
        dep_list = dep_map[mid]
        dep = random.choice(dep_list) if dep_list and random.random() < 0.6 else None
        proc = random.choice(PROCEDURE_CODES)[0]
        allowed = round(random.uniform(50, 800), 2)
        paid = round(allowed * random.uniform(0.5, 0.9), 2)
        resp = round(allowed - paid, 2)
        status = random.choice(statuses)
        cid = f"CL-{1000+i}"
        snippet = f"{status.title()} claim for {proc} allowed {allowed} paid {paid} resp {resp}"
        eob_file = f"{cid}.json"
        eob_content = {"id": cid, "member_id": mid, "snippet": snippet}
        atomic_write(EOBS / eob_file, json.dumps(eob_content, indent=2))
        claims.append({
            "id": cid,
            "member_id": mid,
            "dependent_id": dep,
            "provider": random.choice(providers),
            "date_of_service": str(date.today() - timedelta(days=random.randint(1, 120))),
            "items": [{"code": proc, "description": proc, "quantity": 1, "amount": allowed}],
            "allowed_amount": allowed,
            "paid_amount": paid,
            "patient_responsibility": resp,
            "status": status,
            "eob_snippet": snippet,
            "eob_file": eob_file,
        })
    return claims

def main():
    write("members", gen_members())
    write("dependents", gen_dependents())
    write("procedure_codes", gen_procedure_codes())
    write("coverages", gen_coverages())
    write("claims", gen_claims())
    print("Seed data written to", DATA)

if __name__ == "__main__":
    main()
