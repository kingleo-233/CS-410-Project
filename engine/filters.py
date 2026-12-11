"""Optional user preferences beyond budget / use case / brand.

Hard filters remove candidates; `priority` changes how the final score is weighted.
Setting any laptop-only filter (OS, screen, weight, refresh rate, OLED) means the user wants a
laptop, so desktop builds are hidden.
"""

KG_PER_LB = 0.4536

# Final score weights per priority (performance, value, match, rating, budget use); each sums to 1.
# "budget" rewards options that use more of the budget (price / budget), so the user's money is spent.
PRIORITIES = {
    "balanced":    {"performance": 0.40, "value": 0.10, "match": 0.15, "rating": 0.10, "budget": 0.25},
    "performance": {"performance": 0.55, "value": 0.05, "match": 0.05, "rating": 0.10, "budget": 0.25},
    "value":       {"performance": 0.30, "value": 0.35, "match": 0.10, "rating": 0.10, "budget": 0.15},
    "rating":      {"performance": 0.25, "value": 0.10, "match": 0.10, "rating": 0.35, "budget": 0.20},
}

# Options shown in the form: (value, label). The first option means "no filter".
OPTIONS = {
    "form": [("", "Laptops and desktops"), ("laptop", "Laptops only"), ("desktop", "Desktop builds only")],
    "priority": [("balanced", "Balanced"), ("performance", "Most performance"), ("value", "Best value"),
                 ("rating", "Best reviewed")],
    "min_ram": [("", "Any"), ("8", "8 GB+"), ("16", "16 GB+"), ("32", "32 GB+"), ("64", "64 GB+")],
    "min_storage": [("", "Any"), ("256", "256 GB+"), ("512", "512 GB+"), ("1000", "1 TB+"), ("2000", "2 TB+")],
    "cpu_brand": [("", "Any"), ("intel", "Intel"), ("amd", "AMD"), ("apple", "Apple"), ("qualcomm", "Qualcomm")],
    "gpu": [("", "Any (integrated is fine)"), ("dedicated", "Dedicated GPU required"), ("nvidia", "NVIDIA GeForce"),
            ("amd", "AMD Radeon"), ("intel", "Intel Arc")],
    "os": [("", "Any"), ("windows", "Windows"), ("macos", "macOS")],
    "screen": [("", "Any"), ("compact", "Compact (14\" or less)"), ("standard", "Standard (15-16\")"),
               ("large", "Large (17\" or more)")],
    "max_weight": [("", "Any"), ("3", "Under 3 lb"), ("4", "Under 4 lb"), ("5", "Under 5 lb")],
    "min_refresh": [("", "Any"), ("120", "120 Hz+"), ("144", "144 Hz+"), ("240", "240 Hz+")],
}

SCREEN_RANGES = {"compact": (0, 14.5), "standard": (14.5, 16.5), "large": (16.5, 99)}


def clean(raw):
    """Validate a dict of raw string preferences (e.g. from a query string). Unknown values are dropped."""
    raw = raw or {}
    p = {}
    for key, opts in OPTIONS.items():
        v = str(raw.get(key) or "").strip().lower()
        if v and v in {o for o, _ in opts}:
            p[key] = v
    for key in ("min_ram", "min_storage", "min_refresh"):
        if key in p:
            p[key] = int(p[key])
    if "max_weight" in p:
        p["max_weight"] = float(p["max_weight"])
    p["oled"] = str(raw.get("oled", "")).lower() in ("1", "true", "on", "yes")
    p.setdefault("priority", "balanced")
    return p


def cpu_vendor(name):
    n = name.lower()
    if "apple" in n or n.startswith(("m1", "m2", "m3", "m4", "m5", "a1")):
        return "apple"
    if "snapdragon" in n or "qualcomm" in n:
        return "qualcomm"
    if "ryzen" in n or "amd" in n or "athlon" in n:
        return "amd"
    return "intel"  # Core, Core Ultra, Celeron, Pentium, N-series


def gpu_vendor(name):
    n = name.lower()
    if "geforce" in n or "rtx" in n or "gtx" in n:
        return "nvidia"
    if "radeon" in n:
        return "amd"
    if "arc" in n or "intel" in n or "iris" in n or "uhd" in n:
        return "intel"
    return "other"  # Apple, Snapdragon


def _gpu_ok(name, dedicated, want):
    if not want:
        return True
    if not dedicated:
        return False
    return want == "dedicated" or gpu_vendor(name) == want


def laptop_ok(it, p):
    if p.get("form") == "desktop":
        return False
    if it["ram_gb"] < p.get("min_ram", 0) or it["storage_gb"] < p.get("min_storage", 0):
        return False
    if p.get("cpu_brand") and cpu_vendor(it["cpu"]["chip"]) != p["cpu_brand"]:
        return False
    if not _gpu_ok(it["gpu"]["chip"], it["gpu"].get("dedicated"), p.get("gpu")):
        return False
    is_mac = (it.get("brand") or "").lower() == "apple"
    if p.get("os") == "macos" and not is_mac or p.get("os") == "windows" and is_mac:
        return False
    if p.get("screen"):
        lo, hi = SCREEN_RANGES[p["screen"]]
        if not it.get("screen_in") or not lo <= it["screen_in"] < hi:
            return False
    if p.get("max_weight") and (not it.get("weight_kg") or it["weight_kg"] > p["max_weight"] * KG_PER_LB):
        return False
    if p.get("min_refresh") and (it.get("refresh_hz") or 60) < p["min_refresh"]:
        return False
    if p.get("oled") and not it.get("oled"):
        return False
    return True


LAPTOP_ONLY = ("os", "screen", "max_weight", "min_refresh", "oled")


def desktops_allowed(p):
    """Hidden when laptops are asked for, when a laptop-only filter is set, or for Apple/Qualcomm CPUs
    (not sold as desktop parts)."""
    return (p.get("form") != "laptop" and not any(p.get(k) for k in LAPTOP_ONLY)
            and p.get("cpu_brand") not in ("apple", "qualcomm"))


def filter_parts(catalog, p):
    """Restrict the CPUs / GPUs the build generator may use. Returns (catalog, integrated graphics allowed)."""
    cat = dict(catalog)
    if p.get("cpu_brand"):
        cat["cpu"] = [c for c in catalog["cpu"] if cpu_vendor(c["name"]) == p["cpu_brand"]]
    if p.get("gpu"):
        cat["gpu"] = [g for g in catalog["gpu"] if _gpu_ok(g["chipset"], True, p["gpu"])]
    return cat, not p.get("gpu")


def describe(p):
    """Short human-readable list of the active filters."""
    out = []
    for key, opts in OPTIONS.items():
        if key == "priority" or key not in p:
            continue
        label = dict(opts).get(str(p[key]) if not isinstance(p[key], float) else f"{p[key]:g}")
        if label:
            out.append(label)
    if p.get("oled"):
        out.append("OLED screen")
    return out
