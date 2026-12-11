"""Unified ranking of laptops and generated desktop builds.

S = 0.40*P + 0.10*V + 0.15*M + 0.10*R + 0.25*B  (default "balanced" priority; see engine/filters.PRIORITIES)
  P  performance for the use case (weighted 0-1 features)
  V  value: P per dollar, scaled so the best value among candidates = 1
  M  match: brand preference, portability need, free-text BM25 relevance
  R  rating: Bayesian-averaged stars (few reviews are pulled toward the average)
  B  budget use: price / budget, so options that spend the budget rank higher
"""
import re

from . import filters, query_parser
from .builder import generate_builds
from .data import load
from .features import features, performance, portability
from .profiles import LABELS, MINIMUMS, USE_CASES, WEIGHTS
from .search import BM25

BAYES_M = 25  # pseudo-review count for the Bayesian average


def _weights(use_case, boosts):
    w = dict(WEIGHTS[use_case])
    for k, v in boosts.items():
        w[k] = w.get(k, 0) + v
    total = sum(w.values())
    return {k: v / total for k, v in w.items()}


def _global_rating(items):
    rated = [i for cat in items.values() for i in cat if i.get("rating") and i.get("rating_count")]
    n = sum(i["rating_count"] for i in rated)
    return sum(i["rating"] * i["rating_count"] for i in rated) / n if n else 4.3


def bayes_rating(item, prior):
    n = item.get("rating_count") or 0
    avg = item.get("rating") or prior
    return (n * avg + BAYES_M * prior) / (n + BAYES_M)


def _rating_score(stars):
    return max(0.0, min(1.0, (stars - 3.5) / 1.5))


def _pick_peripheral(items, prior):
    """Cheapest well-rated item (falls back to the cheapest)."""
    good = [i for i in items if bayes_rating(i, prior) >= 4.3]
    pool = good or items
    return min(pool, key=lambda i: i["price"]) if pool else None


def _short_cpu(name):
    s = name.split(" - ", 1)[-1]
    return re.split(r"\s+\d+(?:th Gen|-Core)", s)[0].strip()


def _laptop_candidate(it, weights):
    f = features(it["cpu"]["single"], it["cpu"]["multi"], it["gpu"]["score"], it["ram_gb"], it["storage_gb"],
                 it["display"])
    return {
        "id": it["id"], "kind": "laptop", "name": it["name"], "price": it["price"], "brand": it["brand"],
        "url": it.get("url"), "feats": f, "perf": performance(f, weights), "portability": portability(it),
        "rating": {"avg": it.get("rating"), "count": it.get("rating_count") or 0}, "_rating_items": [it],
        "specs": {
            "CPU": it["cpu"]["chip"], "Graphics": it["gpu"]["chip"], "Memory": f"{it['ram_gb']} GB",
            "Storage": f"{it['storage_gb']:,} GB" if it["storage_gb"] < 1000 else f"{it['storage_gb'] / 1000:g} TB",
            "Screen": f"{it['screen_in']:g}\"" + (f" {it['refresh_hz']:.0f}Hz" if it.get("refresh_hz") else "")
                      + (" OLED" if it.get("oled") else ""),
            "Weight": f"{it['weight_kg'] / filters.KG_PER_LB:.1f} lb ({it['weight_kg']} kg)" if it.get("weight_kg") else "n/a",
        },
        "text": it["name"],
    }


def _build_candidate(b, weights, peripherals):
    parts = b["parts"]
    cpu, gpu = parts["cpu"], parts.get("gpu")
    gpu_name = gpu["chipset"] if gpu else f"{cpu['igpu']['chip']} (integrated)"
    order = ["cpu", "gpu", "motherboard", "memory", "storage", "psu", "case", "cooler"]
    plist = [{"type": t, **{k: parts[t][k] for k in ("name", "price", "url", "rating", "rating_count")}}
             for t in order if parts.get(t)]
    plist += [{"type": p["type"], **{k: p[k] for k in ("name", "price", "url", "rating", "rating_count")}}
              for p in peripherals]
    price = round(b["price"] + sum(p["price"] for p in peripherals), 2)
    monitor = next((p for p in peripherals if p["type"] == "monitor"), None)
    from .builder import build_features
    f = build_features(parts, monitor)
    return {
        "id": "build-" + "-".join(str(parts[t]["sku"]) for t in order if parts.get(t)),
        "kind": "desktop", "name": f"Desktop build: {_short_cpu(cpu['name'])} + {gpu_name}",
        "price": price, "brand": None, "url": None, "feats": f, "perf": performance(f, weights), "portability": 0.0,
        "rating": None, "_rating_items": [parts[t] for t in order if parts.get(t)] + peripherals,
        "parts": plist, "peripherals_included": bool(peripherals),
        "_parts": parts,
        "specs": {
            "CPU": f"{_short_cpu(cpu['name'])} ({cpu['cores']} cores)", "Graphics": gpu_name,
            "Memory": f"{parts['memory']['capacity_gb']} GB {parts['memory']['ddr']}",
            "Storage": f"{parts['storage']['capacity_gb']:,} GB" if parts['storage']['capacity_gb'] < 1000
                       else f"{parts['storage']['capacity_gb'] / 1000:g} TB",
            "Power supply": f"{parts['psu']['wattage']} W", "Case": parts["case"]["max_board"],
        },
        "text": " ".join(p["name"] for p in plist) + " desktop tower pc build",
    }


def candidates(budget, use_case, portable=False, own_peripherals=False, brand=None, query="", prefs=None):
    """Build and score every candidate. Returns (scored list sorted by total score, context).

    prefs: optional dict of extra preferences (see engine/filters.py), already cleaned or raw strings.
    """
    if use_case not in USE_CASES:
        raise ValueError(f"unknown use case {use_case!r}")
    data = load()
    items = data["items"]
    p = filters.clean(prefs)
    q = query_parser.parse(query)
    if not p.get("form") and q["form"]:
        p["form"] = q["form"]  # "laptop" / "desktop" typed in the description
    weights = _weights(use_case, q["boosts"])
    mins = dict(MINIMUMS[use_case])
    mins["ram_gb"] = max(mins["ram_gb"], p.get("min_ram", 0))
    mins["storage_gb"] = max(mins["storage_gb"], p.get("min_storage", 0))
    score_w = filters.PRIORITIES[p["priority"]]
    portable = portable or q["portable"]
    brands = [brand] if brand else q["brands"]
    prior = _global_rating(items)

    cands = []
    for it in items["laptop"]:
        if (it["price"] <= budget and it["ram_gb"] >= mins["ram_gb"] and it["storage_gb"] >= mins["storage_gb"]
                and it["gpu"]["score"] >= mins["gpu"] and filters.laptop_ok(it, p)):
            cands.append(_laptop_candidate(it, weights))
    peripherals = []
    if not portable and filters.desktops_allowed(p):
        if not own_peripherals:
            peripherals = [p for p in (_pick_peripheral(items["monitor"], prior),
                                       _pick_peripheral(items["keyboard_mouse"], prior)) if p]
        pc_budget = budget - sum(p["price"] for p in peripherals)
        monitor = next((p for p in peripherals if p["type"] == "monitor"), None)
        catalog = {k: items[k] for k in ("cpu", "gpu", "motherboard", "memory", "storage", "psu", "case", "cooler")}
        catalog, allow_igpu = filters.filter_parts(catalog, p)
        if pc_budget > 0 and catalog["cpu"] and catalog["motherboard"]:
            for b in generate_builds(catalog, pc_budget, use_case, weights, monitor, mins=mins, allow_igpu=allow_igpu):
                cands.append(_build_candidate(b, weights, peripherals))
    if not cands:
        return [], {"weights": weights, "query": q, "portable": portable, "brands": brands, "prefs": p,
                    "score_weights": score_w}

    # value
    best_ratio = max(c["perf"] / c["price"] for c in cands)
    # text relevance
    text_scores = BM25([c["text"] for c in cands]).scores(q["terms"]) if q["terms"] else [0] * len(cands)
    max_text = max(text_scores)
    use_text = bool(q["terms"]) and max_text > 0  # ignore words that match nothing
    for c, ts in zip(cands, text_scores):
        c["value"] = (c["perf"] / c["price"]) / best_ratio
        # rating: Bayesian stars; builds use the price-weighted average of their parts
        stars = sum(bayes_rating(i, prior) * i["price"] for i in c["_rating_items"]) / sum(
            i["price"] for i in c["_rating_items"])
        c["stars_adj"] = stars
        c["rating_score"] = _rating_score(stars)
        # match
        parts = []
        if brands:
            parts.append(1.0 if c["brand"] and c["brand"].lower() in {b.lower() for b in brands} else
                         0.5 if c["kind"] == "desktop" else 0.0)
        if portable:
            parts.append(c["portability"])
        c["text_score"] = ts / max_text if use_text else 0
        if use_text:
            parts.append(c["text_score"])
        c["match"] = sum(parts) / len(parts) if parts else 0.5
        c["budget_use"] = min(1.0, c["price"] / budget)
        c["total"] = (score_w["performance"] * c["perf"] + score_w["value"] * c["value"]
                      + score_w["match"] * c["match"] + score_w["rating"] * c["rating_score"]
                      + score_w["budget"] * c["budget_use"])
    cands.sort(key=lambda c: -c["total"])
    ctx = {"weights": weights, "query": q, "portable": portable, "brands": brands, "prior": prior, "prefs": p,
           "score_weights": score_w}
    return cands, ctx


def _reasons(c, cands, budget, use_case, ctx):
    r = []
    max_perf = max(x["perf"] for x in cands)
    if c["perf"] == max_perf:
        r.append(f"Highest performance for {USE_CASES[use_case]} within your budget")
    elif c["perf"] >= 0.9 * max_perf:
        r.append("Close to the top on performance")
    if c["value"] == 1.0:
        r.append("Best performance per dollar of all options")
    elif c["value"] >= 0.85:
        r.append("Excellent performance per dollar")
    top = max(ctx["weights"], key=lambda k: ctx["weights"][k] * c["feats"][k])
    r.append(f"Strongest point for this use: {LABELS[top]} ({c['specs'].get({'cpu_single': 'CPU', 'cpu_multi': 'CPU', 'gpu': 'Graphics', 'ram': 'Memory', 'storage': 'Storage'}.get(top, 'Screen'), '')})".replace(" ()", ""))
    if c["kind"] == "laptop" and c["rating"]["count"] >= 50 and (c["rating"]["avg"] or 0) >= 4.6:
        r.append(f"Highly rated: {c['rating']['avg']}★ from {c['rating']['count']:,} reviews")
    if ctx["portable"] and c["portability"] >= 0.7:
        r.append("Light and easy to carry")
    if ctx["brands"] and c["brand"] and c["brand"].lower() in {b.lower() for b in ctx["brands"]}:
        r.append("Matches your brand preference")
    if c.get("text_score", 0) >= 0.5:
        r.append("Matches your description: " + ", ".join(ctx["query"]["terms"][:4]))
    if c["kind"] == "desktop":
        r.append("Includes a monitor and keyboard/mouse" if c["peripherals_included"]
                 else "Uses your existing monitor and keyboard/mouse")
    if c["budget_use"] >= 0.9:
        r.append(f"Uses {c['budget_use']:.0%} of your budget")
    elif budget - c["price"] >= 0.15 * budget:
        r.append(f"${budget - c['price']:,.0f} under budget")
    return r


MAX_DESKTOPS = 5  # builds are often near-duplicates; show at most this many


def diversify(cands, limit):
    out, desktops = [], 0
    for c in cands:
        if c["kind"] == "desktop":
            if desktops >= MAX_DESKTOPS:
                continue
            desktops += 1
        out.append(c)
        if len(out) == limit:
            break
    return out


def recommend(budget, use_case, portable=False, own_peripherals=False, brand=None, query="", limit=15, prefs=None):
    cands, ctx = candidates(budget, use_case, portable, own_peripherals, brand, query, prefs)
    meta = load()["meta"]
    results = []
    for rank, c in enumerate(diversify(cands, limit), 1):
        out = {k: c[k] for k in ("id", "kind", "name", "price", "url", "specs")}
        out["rank"] = rank
        out["scores"] = {"total": round(c["total"], 3), "performance": round(c["perf"], 3),
                         "value": round(c["value"], 3), "match": round(c["match"], 3),
                         "rating": round(c["rating_score"], 3), "budget": round(c["budget_use"], 3)}
        out["rating"] = c["rating"] or {"avg": round(c["stars_adj"], 2), "count": None, "note": "average of parts"}
        out["parts"] = c.get("parts")
        out["reasons"] = _reasons(c, cands, budget, use_case, ctx)
        results.append(out)
    return {
        "results": results, "total_candidates": len(cands),
        "laptops": sum(c["kind"] == "laptop" for c in cands), "desktops": sum(c["kind"] == "desktop" for c in cands),
        "understood": ctx["query"]["matched"] if cands else [],
        "filters": filters.describe(ctx["prefs"]),
        "priority": ctx["prefs"]["priority"],
        "score_weights": ctx["score_weights"],
        "data": {"source": meta["source"]},
    }


# ---- baselines for evaluation (same candidate pool, different ordering)

def baseline(cands, mode):
    if mode == "most_expensive":
        return sorted(cands, key=lambda c: -c["price"])
    if mode == "gpu_only":
        return sorted(cands, key=lambda c: (-c["feats"]["gpu"], c["price"]))
    raise ValueError(mode)
