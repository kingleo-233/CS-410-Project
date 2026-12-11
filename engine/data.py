"""Load data/processed.json once and reload it when the file changes."""
import json

from pipeline.common import PROCESSED

_cache = {"mtime": None, "data": None}


def load():
    if not PROCESSED.exists():
        raise FileNotFoundError("data/processed.json not found. Run: python -m pipeline.build_dataset")
    mtime = PROCESSED.stat().st_mtime
    if _cache["mtime"] != mtime:
        with open(PROCESSED, encoding="utf-8") as f:
            _cache["data"] = json.load(f)
        _cache["mtime"] = mtime
    return _cache["data"]
