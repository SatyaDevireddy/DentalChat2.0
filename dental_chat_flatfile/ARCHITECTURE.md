# Architecture Overview

## System Design

This is a lightweight MVP dental insurance chatbot that uses flat JSON files for data storage and integrates with a local LLM (LM Studio) for natural language queries. The system enforces a critical safety rule: **authoritative numeric fields must come from JSON files, not the LLM**.

## High-Level Architecture

```
┌─────────────┐
│   Browser   │
│  (Web UI)   │
└──────┬──────┘
       │ HTTP/JSON
       ▼
┌─────────────────────────────────────────────┐
│         FastAPI Application                 │
│  ┌──────────────────────────────────────┐  │
│  │  Routes (members, claims, chat, etc) │  │
│  └────────────┬─────────────────────────┘  │
│               ▼                             │
│  ┌──────────────────────────────────────┐  │
│  │       Orchestrator                    │  │
│  │  - Intent detection                   │  │
│  │  - Query repos for context            │  │
│  │  - Extract authoritative numerics     │  │
│  │  - Call LLM with system prompt        │  │
│  │  - Post-process response              │  │
│  └───┬────────────────────┬─────────────┘  │
│      │                    │                 │
│      ▼                    ▼                 │
│  ┌────────┐        ┌──────────────┐        │
│  │ Repos  │        │  LLM Client  │        │
│  └───┬────┘        └──────┬───────┘        │
│      │                    │                 │
└──────┼────────────────────┼─────────────────┘
       │                    │
       ▼                    ▼
┌─────────────┐      ┌──────────────┐
│ FileStore   │      │  LM Studio   │
│ (JSON cache)│      │  HTTP API    │
└──────┬──────┘      └──────────────┘
       │
       ▼
┌─────────────┐
│  data/*.json│
│  data/eobs/ │
└─────────────┘
```

## Core Components

### 1. Data Layer (`src/api/utils/`)

#### FileStore

- **Purpose**: In-memory caching layer over flat JSON files
- **Features**:
  - TTL-based cache (default 30s)
  - Thread-safe read operations (RLock)
  - Support for list and dict-based JSON structures
  - Query interface with predicates
- **Key Methods**:
  - `list(resource)` → returns all items
  - `get_by_id(resource, id)` → returns single item
  - `query(resource, predicate)` → filtered results
  - `write(resource, obj)` → atomic write (seeder only)

#### Atomic Write

- **Purpose**: Safe concurrent writes to JSON files
- **Implementation**:
  - `tempfile.mkstemp()` for temp file creation
  - `os.replace()` for atomic rename (POSIX semantics on Windows)
  - `portalocker` for advisory file locking
  - Lock file pattern: `{filename}.lock`
- **Usage**: Only by seeder and admin scripts; normal API operations are read-only

### 2. Domain Models (`src/api/models/`)

#### domain.py

Pydantic models representing business entities:

- **Member**: `id`, `name`, `dob`
- **Dependent**: `id`, `member_id`, `name`, `relationship`, `dob`
- **Claim**: `id`, `member_id`, `dependent_id`, `provider`, `date_of_service`, `items`, **`allowed_amount`**, **`paid_amount`**, **`patient_responsibility`**, `status`, `eob_snippet`, `eob_file`
- **Coverage**: `id`, `plan_name`, `member_id`, `rules[]`
- **ProcedureCode**: `code`, `short_description`, `long_description`, `typical_coverage_notes`

#### dto.py

API request/response models:

- **ChatRequest**: `memberId`, `dependentId?`, `query`
- **ChatResponse**: `text`, `sources[]`, **`fields`**, `model`, `unverified`

### 3. Repository Layer (`src/api/services/repositories.py`)

Abstraction over FileStore that returns domain objects:

#### MemberRepo

- `list_members()` → Member[]
- `get_member(member_id)` → Member | None
- `get_dependents(member_id)` → Dependent[]

#### ClaimsRepo

- `list_claims(member_id, provider?, status?)` → Claim[]
- `get_claim(member_id, claim_id)` → Claim | None
- `query_claims_by_date_or_provider(...)` → Claim[]

#### CoverageRepo

- `get_coverages(member_id)` → Coverage[]
- `find_applicable_coverage(member_id, procedure_code, date)` → Coverage | None

#### ProcedureRepo

- `search_codes(query)` → ProcedureCode[] (limit 25)

**Note**: All repos parse dates using `_parse_date()` helper that handles ISO format and YYYY-MM-DD strings.

### 4. LLM Client Layer (`src/api/services/llm_client.py`)

#### Interface

```python
async def ask(system_prompt, user_prompt, context_chunks, timeout) -> dict
```

#### LmStudioClient

- Connects to LM Studio HTTP endpoint (default: `localhost:1234/v1/chat/completions`)
- Sends OpenAI-compatible chat completion requests
- Supports both `message.content` and `text` response formats
- Returns: `{"text": str, "raw": dict, "model": str}`

#### MockLlmClient

- Deterministic responses for testing/dev
- Echoes context chunk IDs and fields
- Returns: `{"text": "Referenced sources: ...", "raw": {...}, "model": "mock-llm"}`

### 5. Orchestration Layer (`src/api/services/orchestrator.py`)

**Core responsibility**: Coordinate repos, LLM, and enforce numeric safety.

#### Intent Detection

Simple keyword-based classification:

- `claim` → keywords: claim, paid, denied, allowed, responsibility, eob
- `coverage` → keywords: coverage, covered, benefit, waiting, annual, max
- `procedure` → keywords: code, procedure, cdt, d0120, crown, filling
- `estimate` → keywords: estimate, how much, cost, copay
- `general` → fallback

#### Query Flow

1. **Validate member** and optional dependent
2. **Detect intent** from query text
3. **Query repos** based on intent (limit to top 3 items):
   - `claim` intent → list claims, extract numeric fields
   - `coverage` intent → get coverages, extract annual_max
   - `procedure` intent → search procedure codes
   - `general` → mix of claims + coverage
4. **Build context chunks**:
   ```python
   {
     "id": "claim:CL-1000",
     "type": "claim",
     "snippet": "Paid claim for D2750...",
     "fields": {
       "allowed_amount": 800.0,
       "paid_amount": 640.0,
       "patient_responsibility": 160.0
     }
   }
   ```
5. **Format prompts**:
   - **System prompt**: Instructs LLM to use only CONTEXT, cite sources, not invent numbers
   - **User prompt**: Includes query + serialized context chunks
6. **Call LLM** via `llm_client.ask()`
7. **Post-process**:
   - Truncate text if > 1000 chars
   - Aggregate `fields` from context chunks (repo values only)
   - Mark `unverified=true` if no sources present
   - Return `ChatResponse`

#### Safety Rule Enforcement

- Numeric fields (`allowed_amount`, `paid_amount`, `patient_responsibility`, `annual_max`) are **always** extracted from repo JSON objects
- LLM output is informative only; numeric values in `ChatResponse.fields` come from the backend
- If LLM includes numbers in its text, they are advisory; the UI/client should trust `fields` over parsed text

### 6. API Routes (`src/api/routes/`)

#### members.py

- `GET /api/members` → list all members
- `GET /api/members/{member_id}/dependents` → dependents for member

#### claims.py

- `GET /api/members/{member_id}/claims?provider=&status=` → filtered claims
- `GET /api/members/{member_id}/claims/{claim_id}` → single claim

#### procedures.py

- `GET /api/procedure-codes?query=` → search codes

#### chat.py

- `POST /api/chat/query` → main chatbot endpoint
  - Body: `ChatRequest`
  - Response: `ChatResponse`

#### main.py

- `GET /api/mock-files/{filename}` → serves EOB files from `data/eobs/`
- `GET /web` → static web UI (mounted from `src/web/`)

### 7. Dependency Injection (`src/api/deps.py`)

FastAPI dependencies for clean separation:

- `get_store()` → FileStore singleton
- `get_member_repo(store)` → MemberRepo
- `get_claims_repo(store)` → ClaimsRepo
- `get_coverage_repo(store)` → CoverageRepo
- `get_procedure_repo(store)` → ProcedureRepo
- `get_llm_client()` → LmStudioClient or MockLlmClient based on `LLM_USE_MOCK`

### 8. Configuration (`src/api/config.py`)

Environment variables (loaded via `python-dotenv`):

- `LM_STUDIO_ENDPOINT` → LLM HTTP endpoint (default: `http://localhost:1234/v1/chat/completions`)
- `LM_MODEL_NAME` → model identifier (default: `local-test-model`)
- `DATA_DIR` → path to JSON files (default: `./data`)
- `LLM_USE_MOCK` → use mock LLM for dev/test (default: `true`)

### 9. Data Seeder (`src/seeder/seed.py`)

- Generates synthetic/mock JSON datasets
- **Idempotent**: Overwrites existing files atomically
- Creates:
  - 3 members, 3 dependents
  - 10 claims with varied statuses (paid/denied/pending)
  - 15 procedure codes (CDT-like: D0120, D1110, D2750, etc.)
  - 2 coverage plans with rules
  - Per-claim EOB JSON files in `data/eobs/`
- **Usage**: `python src/seeder/seed.py`

### 10. Web UI (`src/web/`)

Minimal single-page app using vanilla JavaScript:

- **index.html**: Layout with member selector, query textarea, response display
- **app.js**:
  - Loads members via `GET /api/members`
  - Submits chat queries via `POST /api/chat/query`
  - Displays `text`, `fields`, `sources`, `model`, latency
  - Clickable source links open EOB files via `GET /api/mock-files/{filename}`

## Data Flow Example

### User Query: "Was my crown claim paid?"

1. **Browser** → `POST /api/chat/query`

   ```json
   { "memberId": "M-1001", "query": "Was my crown claim paid?" }
   ```

2. **Orchestrator**:

   - Validates member `M-1001` exists
   - Detects intent: `claim` (keyword: "claim", "paid")
   - Queries `ClaimsRepo.list_claims("M-1001")` → returns top 3 claims
   - Extracts numeric fields from Claim objects:
     ```python
     {
       "allowed_amount": 800.0,
       "paid_amount": 640.0,
       "patient_responsibility": 160.0
     }
     ```
   - Builds context chunks with IDs, snippets, and fields
   - Sends to LLM:
     - System prompt: "Use only CONTEXT... cite sources... do not invent numbers..."
     - User prompt: "USER_QUERY: Was my crown claim paid?\n\nCONTEXT:\nID=claim:CL-1001 TYPE=claim SNIPPET=Paid claim for D2750... FIELDS: allowed_amount=800.0, paid_amount=640.0..."

3. **LM Studio** (via `LmStudioClient`):

   - Processes prompt
   - Returns natural language answer citing `claim:CL-1001`

4. **Orchestrator**:

   - Receives LLM text: "Yes, your crown claim CL-1001 was paid. The allowed amount was $800..."
   - Aggregates `fields` from context chunks (repo values)
   - Builds `ChatResponse`:
     ```json
     {
       "text": "Yes, your crown claim CL-1001 was paid...",
       "sources": ["claim:CL-1001"],
       "fields": {
         "allowed_amount": 800.0,
         "paid_amount": 640.0,
         "patient_responsibility": 160.0
       },
       "model": "local-test-model",
       "unverified": false
     }
     ```

5. **Browser** → Displays response with numeric fields and clickable source link

## Concurrency & Performance

### Reads

- **In-memory cache** (FileStore) with 30s TTL
- **Thread-safe** via RLock
- No database overhead; sub-millisecond lookups for small datasets

### Writes

- **Atomic** via tempfile + os.replace
- **Advisory locks** via portalocker (cross-platform)
- **Rare**: Only seeder/admin scripts write; normal API is read-only

### Scalability Notes

- Flat-file approach is **MVP/dev only**
- For production:
  - Replace FileStore with PostgreSQL/MongoDB
  - Add connection pooling
  - Implement proper transaction isolation
  - Add backups and replication

## Security Considerations

### Current (MVP)

- **No authentication**: Every request includes `memberId` for scoping
- **No encryption**: Local HTTP only
- **Path traversal protection**: `get_mock_file` validates paths are within `data/eobs/`
- **No real PHI**: All data is synthetic/mock

### Production Requirements

- OAuth2/JWT authentication
- HTTPS/TLS
- Field-level encryption for PHI
- Audit logging
- Rate limiting
- CORS restricted to known origins

## Testing Strategy

### Unit Tests (`src/tests/`)

#### test_repos.py

- Validates FileStore and repositories load seeded data
- Asserts numeric fields are present in claims
- Tests procedure code search

#### test_orchestrator.py

- Uses `MockLlmClient` for deterministic behavior
- Validates end-to-end orchestration flow
- Asserts `ChatResponse` includes:
  - Numeric `fields` from repos
  - Source IDs
  - `unverified=false` when sources present

### Running Tests

```powershell
pytest -q
```

All tests run without LM Studio (use MockLlmClient by default).

## Deployment

### Local Development

```powershell
# 1. Create venv
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install deps
pip install -r requirements.txt

# 3. Seed data
python src/seeder/seed.py

# 4. Start LM Studio (optional)
# Ensure model loaded on port 1234

# 5. Configure
# Edit .env: LLM_USE_MOCK=false, LM_STUDIO_ENDPOINT=http://localhost:1234/v1/chat/completions

# 6. Run server
uvicorn src.api.main:app --reload --port 8000

# 7. Open browser
# http://localhost:8000/web
```

### Production Considerations

- Use production ASGI server (gunicorn + uvicorn workers)
- Environment-specific config (dev/staging/prod)
- Structured logging (JSON format)
- Health check endpoints
- Metrics (Prometheus)
- Replace flat files with database
- Container deployment (Docker/K8s)

## Key Design Decisions

### 1. Flat Files for MVP

- **Why**: Simplicity, no database setup, fast iteration
- **Tradeoff**: No concurrency, no transactions, manual backups
- **Migration Path**: Repos abstract storage; swap FileStore for DB adapter

### 2. Authoritative Numeric Fields

- **Why**: LLMs can hallucinate numbers; insurance data must be accurate
- **How**: Extract from JSON before calling LLM; place in `ChatResponse.fields`
- **Client Rule**: Always display `fields` values, not parsed text

### 3. Intent-Based Context Retrieval

- **Why**: Limit context size for faster LLM calls and token efficiency
- **How**: Keyword-based intent detection → query relevant repos only
- **Tradeoff**: Simple but not ML-based; can be improved with embeddings

### 4. Mock LLM by Default

- **Why**: Enable development/testing without running LM Studio
- **How**: `MockLlmClient` returns deterministic responses with source echoing
- **Benefit**: Fast CI/CD, no external dependencies for tests

### 5. Minimal Web UI

- **Why**: Avoid Node.js toolchain; keep it simple
- **How**: Vanilla JS with fetch API
- **Upgrade Path**: Replace with React/Vue if needed (component in README)

## Extension Points

### Adding New Data Types

1. Add Pydantic model in `domain.py`
2. Create repository class in `repositories.py`
3. Add dependency in `deps.py`
4. Update seeder to generate data
5. Add routes as needed

### Custom Intent Handlers

1. Extend `_detect_intent()` in `orchestrator.py`
2. Add case in `handle()` to query new repos
3. Build context chunks with appropriate fields

### Alternative LLM Providers

1. Implement `LlmClient` interface (e.g., `OpenAIClient`, `AnthropicClient`)
2. Update `deps.py` to select based on config
3. Handle provider-specific request/response formats

### Database Migration

1. Create SQL/NoSQL schema matching domain models
2. Implement new `Store` class with database client
3. Update repos to use new store
4. Keep `FileStore` for seeding/testing

## Troubleshooting

### Common Issues

**Import errors (ModuleNotFoundError: src)**

- Ensure working directory is project root (`dental_chat_flatfile/`)
- Tests/seeder add project root to `sys.path`

**LLM connection timeout**

- Check LM Studio is running on correct port (default: 1234)
- Verify `LM_STUDIO_ENDPOINT` in `.env`
- Check firewall/network settings

**Empty responses from LLM**

- LM Studio may not have a model loaded
- Check LM Studio logs for errors
- Verify endpoint returns valid JSON

**Numeric fields missing in ChatResponse**

- Check seeder created claims with numeric values
- Verify repo extracts fields correctly (add debug logging)
- Ensure orchestrator aggregates fields from context chunks

**File locking errors on Windows**

- Ensure no other process has files open
- `portalocker` should handle this; check permissions

## Future Enhancements

- **Semantic search**: Use embeddings for better intent detection and context retrieval
- **Multi-turn conversations**: Session management, conversation history
- **Streaming responses**: Server-sent events for real-time LLM output
- **Admin UI**: Manage members, claims, coverages without editing JSON
- **Audit trail**: Log all queries and responses for compliance
- **A/B testing**: Compare LLM prompt variations
- **Fine-tuning**: Adapt LLM to dental insurance domain
- **Multi-modal**: Support document uploads (EOBs, X-rays)
