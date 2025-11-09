from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pathlib import Path
from .config import DATA_DIR
from .routes.members import router as members_router
from .routes.claims import router as claims_router
from .routes.chat import router as chat_router
from .routes.procedures import router as procedures_router
import logging, time, uuid
from .utils.logging_utils import setup_logging, with_rid

setup_logging()
app = FastAPI(title="Dental Chat Flat-file MVP")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(members_router)
app.include_router(claims_router)
app.include_router(procedures_router)
app.include_router(chat_router)

web_dir = Path(__file__).resolve().parent.parent / "web"
app.mount("/web", StaticFiles(directory=str(web_dir), html=True), name="web")

# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger = logging.getLogger("app")
    rid = request.headers.get("x-request-id") or str(uuid.uuid4())
    start = time.perf_counter()
    adapter = with_rid(logger, rid)
    # propagate rid downstream
    try:
        request.state.rid = rid
    except Exception:
        pass
    adapter.info("request.start", extra={"path": request.url.path, "method": request.method})
    response = await call_next(request)
    dur = int((time.perf_counter() - start) * 1000)
    response.headers["x-request-id"] = rid
    adapter.info("request.end", extra={"path": request.url.path, "method": request.method, "status": response.status_code, "duration_ms": dur})
    return response

@app.get("/api/mock-files/{filename}")
async def get_mock_file(filename: str):
    eobs_dir = Path(DATA_DIR) / "eobs"
    path = (eobs_dir / filename).resolve()
    try:
        if not str(path).startswith(str(eobs_dir.resolve())):
            return JSONResponse(status_code=400, content={"detail": "Invalid path"})
        if not path.exists():
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        return FileResponse(str(path))
    except Exception:
        return JSONResponse(status_code=500, content={"detail": "Error serving file"})
