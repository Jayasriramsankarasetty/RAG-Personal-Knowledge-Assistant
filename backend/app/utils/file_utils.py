"""
File utility helpers — size formatting, path sanitization, MIME detection.
"""
import hashlib
import os
from pathlib import Path


def format_bytes(num_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num_bytes < 1024:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} TB"


def safe_filename(filename: str) -> str:
    """Strip path components and dangerous chars from a filename."""
    name = Path(filename).name
    # Allow only alphanumeric, dash, underscore, dot
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)
    return safe[:200]  # cap length


def file_sha256(path: str) -> str:
    """Compute SHA-256 of a file (for dedup / integrity checks)."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_dir(path: str) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def cleanup_file(path: str) -> bool:
    """Delete a file silently. Returns True if deleted."""
    try:
        os.remove(path)
        return True
    except (FileNotFoundError, PermissionError):
        return False
