"""Local, deliberately read-only P01 synthetic media adapter."""
from pathlib import Path

from .models import SyntheticMediaKey


def synthetic_image_path(storage_key):
    # Exact allowlist prevents traversal, arbitrary file reading or remote fetch.
    if storage_key not in SyntheticMediaKey.values:
        return None
    path = Path(__file__).resolve().parent / "media_fixtures" / storage_key
    return path if path.is_file() else None
