"""Generate compatible desktop builds from store parts within a budget.

For every CPU + GPU pair (plus "no GPU" for CPUs with integrated graphics):
  1. pick the cheapest motherboard / case / PSU / cooler that are compatible,
  2. add the cheapest RAM and SSD meeting the use-case minimums,
  3. spend leftover money on the upgrade (RAM or SSD) with the best gain per dollar.
Builds over budget are dropped; the best build per CPU+GPU pair is kept.
"""
from .compatibility import BOARD_RANK, check, required_psu_watts
from .features import features, performance
from .profiles import MINIMUMS, WEIGHTS


def _cheapest(items, ok=lambda x: True):
    best = None
    for it in items:
        if ok(it) and (best is None or it["price"] < best["price"]):
            best = it
    return best


def build_features(parts, monitor=None):
    cpu, gpu = parts["cpu"], parts.get("gpu")
    gpu_score = gpu["score"] if gpu else cpu["igpu"]["score"]
    display = monitor["display"] if monitor else 0.5  # user's own monitor: unknown, neutral
    return features(cpu["single"], cpu["multi"], gpu_score, parts["memory"]["capacity_gb"],
                    parts["storage"]["capacity_gb"], display)


def _platform(cpu, gpu, catalog):
    """Cheapest compatible motherboard + case + PSU + cooler for this CPU/GPU."""
    need_w = required_psu_watts(cpu, gpu)
    cooler = _cheapest(catalog["cooler"], lambda c: cpu["socket"] in c["sockets"] and c["max_tdp"] >= cpu["tdp"])
    best = None
    for mb in catalog["motherboard"]:
        if mb["socket"] != cpu["socket"]:
            continue
        for case in catalog["case"]:
            if BOARD_RANK[mb["form_factor"]] > BOARD_RANK[case["max_board"]]:
                continue
            if gpu and gpu.get("length_mm") and case.get("max_gpu_mm") and gpu["length_mm"] > case["max_gpu_mm"]:
                continue
            psu = _cheapest(catalog["psu"], lambda p: p["wattage"] >= need_w
                            and (case["psu_form"] == "ATX" or p["form"] == "SFX"))
            if not psu:
                continue
            cost = mb["price"] + case["price"] + psu["price"]
            if best is None or cost < best[0]:
                best = (cost, mb, case, psu)
    if not best or not cooler:
        return None
    _, mb, case, psu = best
    return {"motherboard": mb, "case": case, "psu": psu, "cooler": cooler}


def generate_builds(catalog, budget, use_case, weights=None, monitor=None, keep=12, mins=None, allow_igpu=True):
    """Return up to `keep` builds (dicts with parts, price, perf), best performance first.

    mins overrides the use-case minimums (ram_gb, storage_gb, gpu); allow_igpu=False requires a graphics card.
    """
    weights, mins = weights or WEIGHTS[use_case], mins or MINIMUMS[use_case]
    gpus = ([None] if allow_igpu else []) + catalog["gpu"]
    best_per_pair = {}
    for cpu in catalog["cpu"]:
        for gpu in gpus:
            if gpu is None and not cpu.get("igpu"):
                continue
            gpu_score = gpu["score"] if gpu else cpu["igpu"]["score"]
            if gpu_score < mins["gpu"]:
                continue
            fixed = cpu["price"] + (gpu["price"] if gpu else 0)
            if fixed > budget:
                continue
            key = (cpu["id"], gpu["id"] if gpu else None)
            plat = _platform(cpu, gpu, catalog)
            if not plat:
                continue
            ddr = plat["motherboard"]["ddr"]
            rams = sorted((r for r in catalog["memory"] if r["ddr"] == ddr and r["capacity_gb"] >= mins["ram_gb"]),
                          key=lambda r: r["price"])
            ssds = sorted((s for s in catalog["storage"] if s["capacity_gb"] >= mins["storage_gb"]),
                          key=lambda s: s["price"])
            if not rams or not ssds:
                continue
            parts = {"cpu": cpu, "gpu": gpu, **plat, "memory": rams[0], "storage": ssds[0]}
            total = sum(p["price"] for p in parts.values() if p)
            if total > budget:
                continue
            perf = performance(build_features(parts, monitor), weights)
            # greedy upgrades with leftover money
            improved = True
            while improved:
                improved, best_gain = False, None
                for slot, options in (("memory", rams), ("storage", ssds)):
                    for opt in options:
                        extra = opt["price"] - parts[slot]["price"]
                        if extra <= 0 or total + extra > budget or opt["capacity_gb"] <= parts[slot]["capacity_gb"]:
                            continue
                        trial = {**parts, slot: opt}
                        gain = performance(build_features(trial, monitor), weights) - perf
                        if gain > 0 and (best_gain is None or gain / extra > best_gain[0]):
                            best_gain = (gain / extra, slot, opt, extra, gain)
                if best_gain:
                    _, slot, opt, extra, gain = best_gain
                    parts[slot], total, perf, improved = opt, total + extra, perf + gain, True
            if check(parts):  # should never happen; the checker is the final safety net
                continue
            best_per_pair[key] = {"parts": parts, "price": round(total, 2), "perf": perf}
    builds = sorted(best_per_pair.values(), key=lambda b: -b["perf"])
    # keep the strongest builds plus the best value builds, so cheaper options are represented
    by_value = sorted(best_per_pair.values(), key=lambda b: -b["perf"] / b["price"])
    chosen, seen = [], set()
    for b in builds[: keep * 2 // 3] + by_value[: keep // 3]:
        k = id(b)
        if k not in seen:
            seen.add(k)
            chosen.append(b)
    return chosen
