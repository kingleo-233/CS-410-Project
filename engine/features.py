"""Normalize item specs to 0-1 features on fixed scales, so laptops and desktops are comparable."""
import math


def _log_scale(x, lo, hi):
    if not x or x <= lo:
        return 0.0
    return min(1.0, math.log2(x / lo) / math.log2(hi / lo))


def features(cpu_single, cpu_multi, gpu_score, ram_gb, storage_gb, display):
    return {
        "cpu_single": min(1.0, cpu_single / 7.0),   # ~fastest current desktop chip
        "cpu_multi": min(1.0, cpu_multi / 85.0),
        "gpu": min(1.0, gpu_score / 100.0),          # desktop RTX 4090 = 1.0
        "ram": _log_scale(ram_gb, 4, 64),            # 8GB .25, 16GB .5, 32GB .75, 64GB 1
        "storage": _log_scale(storage_gb, 128, 4000),
        "display": display,
    }


def performance(feats, weights):
    return sum(weights[k] * feats[k] for k in weights) / sum(weights.values())


def portability(item):
    """Laptop portability 0-1 from weight (or screen size when weight is unknown)."""
    if item.get("kind") != "laptop":
        return 0.0
    kg = item.get("weight_kg")
    if kg:
        return round(max(0.0, min(1.0, (3.2 - kg) / 2.2)), 3)
    s = item.get("screen_in") or 15.6
    score = 0.85 if s <= 13.5 else 0.75 if s <= 14.5 else 0.45 if s <= 15.6 else 0.4 if s <= 16 else 0.15
    if item["gpu"].get("dedicated") and item["gpu"]["score"] >= 30:
        score -= 0.1  # big GPUs mean thicker chassis and heavier chargers
    return round(score, 3)
