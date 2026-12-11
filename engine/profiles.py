"""Use-case profiles: feature weights, minimum requirements and build targets."""

USE_CASES = {
    "gaming": "Gaming",
    "office": "Student / office",
    "creative": "Content creation",
    "programming": "Programming",
}

# Weights over normalized (0-1) features; each row sums to 1.
WEIGHTS = {
    "gaming":      {"cpu_single": .15, "cpu_multi": .10, "gpu": .55, "ram": .08, "storage": .05, "display": .07},
    "office":      {"cpu_single": .35, "cpu_multi": .15, "gpu": .05, "ram": .20, "storage": .10, "display": .15},
    "creative":    {"cpu_single": .10, "cpu_multi": .30, "gpu": .25, "ram": .17, "storage": .08, "display": .10},
    "programming": {"cpu_single": .25, "cpu_multi": .30, "gpu": .10, "ram": .22, "storage": .08, "display": .05},
}

# Hard minimums: items below these are not recommended for the use case.
MINIMUMS = {
    "gaming":      {"ram_gb": 16, "storage_gb": 500, "gpu": 14},
    "office":      {"ram_gb": 8,  "storage_gb": 256, "gpu": 0},
    "creative":    {"ram_gb": 16, "storage_gb": 500, "gpu": 7},
    "programming": {"ram_gb": 16, "storage_gb": 500, "gpu": 0},
}

LABELS = {"cpu_single": "single-core CPU speed", "cpu_multi": "multi-core CPU power", "gpu": "graphics",
          "ram": "memory", "storage": "storage", "display": "display"}
