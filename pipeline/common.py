"""Shared paths and small helpers for the data pipeline."""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BENCH = DATA / "benchmarks"
CATALOG_DIR = DATA / "catalog"
PROCESSED = DATA / "processed.json"

# Internal category keys used everywhere in the project.
PART_TYPES = ["cpu", "gpu", "motherboard", "memory", "storage", "psu", "case", "cooler"]
ALL_CATEGORIES = ["laptop"] + PART_TYPES + ["monitor", "keyboard_mouse"]


def read_csv(path):
    """Read a CSV file, skipping comment lines that start with '#'."""
    with open(path, newline="", encoding="utf-8") as f:
        lines = [ln for ln in f if not ln.lstrip().startswith("#")]
    return list(csv.DictReader(lines))


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)


_DROP_WORDS = {"nvidia", "amd", "intel", "processor", "laptop", "gpu", "mobile",
               "with", "chip", "graphics", "card", "desktop"}


def normalize_name(s):
    """Lowercase, unify separators and drop brand/marketing words so chip names compare cleanly."""
    s = s.lower().replace("®", " ").replace("™", " ").replace("(r)", " ").replace("(tm)", " ")
    s = re.sub(r"[-_/,()]", " ", s)
    return " ".join(w for w in s.split() if w not in _DROP_WORDS)
