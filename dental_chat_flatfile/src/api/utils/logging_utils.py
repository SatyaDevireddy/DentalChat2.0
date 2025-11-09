import logging
import os
from datetime import datetime


DEFAULT_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()


class SimpleJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.utcfromtimestamp(record.created).isoformat() + "Z"
        rid = getattr(record, "rid", None)
        base = {
            "ts": ts,
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if rid:
            base["rid"] = rid
        # Attach extra known fields if present
        for key in ("path", "method", "status", "duration_ms", "intent", "model", "items", "endpoint"):
            val = getattr(record, key, None)
            if val is not None:
                base[key] = val
        return str(base)


def setup_logging(level: str | None = None):
    lvl = getattr(logging, (level or DEFAULT_LEVEL), logging.INFO)
    root = logging.getLogger()
    root.setLevel(lvl)
    # Clear existing handlers to avoid duplicates when reloading
    root.handlers.clear()
    handler = logging.StreamHandler()
    handler.setFormatter(SimpleJsonFormatter())
    root.addHandler(handler)


def with_rid(logger: logging.Logger, rid: str) -> logging.LoggerAdapter:
    return logging.LoggerAdapter(logger, extra={"rid": rid})
