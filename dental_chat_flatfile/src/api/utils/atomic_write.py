import tempfile
import os
from typing import Union
from pathlib import Path
import portalocker


def atomic_write(path: Union[str, Path], data: str, mode: str = "w", encoding: str = "utf-8"):
    """Atomically write text data to path using a temp file and os.replace. Uses a file lock to prevent concurrent writers."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = str(path) + ".lock"
    # Use portalocker to lock a small lock file while writing
    with open(lock_path, "w") as lockf:
        portalocker.lock(lockf, portalocker.LOCK_EX)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent))
        try:
            with os.fdopen(fd, mode, encoding=encoding) as tf:
                tf.write(data)
                tf.flush()
                os.fsync(tf.fileno())
            os.replace(tmp, str(path))
        finally:
            try:
                portalocker.unlock(lockf)
            except Exception:
                pass
            try:
                os.remove(lock_path)
            except Exception:
                pass
