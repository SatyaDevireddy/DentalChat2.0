import json
from pathlib import Path
import time
from typing import Any, Callable, Dict, List, Optional
from threading import RLock
from .atomic_write import atomic_write


class FileStore:
    """Simple JSON file-based store with in-memory caching and TTL.

    Methods are read-focused for MVP: list(resource), get_by_id(resource, id), query(resource, predicate)
    Writes use atomic_write and are intended for seeder/admin only.
    """

    def __init__(self, data_dir: str | Path, ttl: int = 30):
        self.data_dir = Path(data_dir)
        self.ttl = ttl
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._meta: Dict[str, float] = {}
        self._lock = RLock()
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, resource: str) -> Path:
        return self.data_dir / f"{resource}.json"

    def _load(self, resource: str) -> Any:
        with self._lock:
            now = time.time()
            if resource in self._cache and (now - self._meta.get(resource, 0.0) < self.ttl):
                return self._cache[resource]
            path = self._path_for(resource)
            if not path.exists():
                self._cache[resource] = []
                self._meta[resource] = now
                return []
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._cache[resource] = data
            self._meta[resource] = now
            return data

    def reload(self, resource: Optional[str] = None):
        """Force reload from disk for a resource or all resources."""
        with self._lock:
            if resource:
                if resource in self._cache:
                    del self._cache[resource]
                if resource in self._meta:
                    del self._meta[resource]
            else:
                self._cache.clear()
                self._meta.clear()

    # Read-only APIs
    def list(self, resource: str) -> List[dict]:
        data = self._load(resource)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            # support dict-of-id -> item
            return list(data.values())
        return []

    def get_by_id(self, resource: str, id: str) -> Optional[dict]:
        data = self._load(resource)
        if isinstance(data, list):
            for item in data:
                if str(item.get("id")) == str(id):
                    return item
        elif isinstance(data, dict):
            return data.get(str(id))
        return None

    def query(self, resource: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [item for item in self.list(resource) if predicate(item)]

    # Write APIs for seeder/admin only
    def write(self, resource: str, obj: Any):
        path = self._path_for(resource)
        atomic_write(path, json.dumps(obj, indent=2, ensure_ascii=False))
        # update cache
        with self._lock:
            self._cache[resource] = obj
            self._meta[resource] = time.time()
