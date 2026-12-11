"""Entity resolution: link chip names found in product titles to benchmark table rows.

Matching is deliberately strict so that, e.g., "Radeon HD 6850" never matches "RX 6800":
  1. exact      - normalized names are equal
  2. contained  - a table name appears in the product text as whole words
                  (the longest such name wins, so "RTX 4070 Ti" beats "RTX 4070")
  3. fuzzy      - difflib similarity >= 0.9 AND both names have exactly the same
                  model numbers (digit groups)
Each result records which step matched, so match accuracy can be reported.

CPU scores are estimated from specs (core count, boost clock, architecture factor),
because store listings give those specs but no benchmark numbers.
"""
import difflib
import re
from functools import lru_cache

from .common import BENCH, normalize_name, read_csv


@lru_cache(maxsize=None)
def _gpu_rows(variant):
    return [{"chip": r["chip"], "key": normalize_name(r["chip"]), "score": float(r["score"]),
             "power_w": float(r["power_w"]) if r["power_w"] else None}
            for r in read_csv(BENCH / "gpu.csv") if r["variant"] == variant]


@lru_cache(maxsize=None)
def _arch_table():
    return {r["arch"]: (float(r["ipc"]), r["hybrid"] == "1") for r in read_csv(BENCH / "cpu_arch.csv")}


@lru_cache(maxsize=None)
def _laptop_cpu_rows():
    return [{**r, "key": normalize_name(r["chip"]), "cores": int(r["cores"]),
             "boost_ghz": float(r["boost_ghz"])} for r in read_csv(BENCH / "laptop_cpu.csv")]


def _numbers(s):
    return sorted(re.findall(r"\d+", s))


def match(text, rows, cutoff=0.9):
    """Return (row, method) for the table row matching `text`, or (None, None)."""
    key = normalize_name(text)
    for r in rows:
        if r["key"] == key:
            return r, "exact"
    padded = f" {key} "
    contained = [r for r in rows if f" {r['key']} " in padded]
    if contained:
        return max(contained, key=lambda r: len(r["key"])), "contained"
    by_key = {r["key"]: r for r in rows}
    for cand in difflib.get_close_matches(key, list(by_key), n=3, cutoff=cutoff):
        if _numbers(cand) == _numbers(key):
            return by_key[cand], "fuzzy"
    return None, None


def match_gpu(text, variant):
    """variant: 'desktop', 'laptop' or 'integrated'. Returns dict or None."""
    row, method = match(text, _gpu_rows(variant))
    if row is None:
        return None
    return {"chip": row["chip"], "score": row["score"], "power_w": row["power_w"], "match": method}


# power class -> (single-thread factor, multi-thread factor)
_POWER = {"desktop": (1.0, 1.0), "hx": (0.97, 0.85), "h": (0.95, 0.70), "u": (0.90, 0.50)}


def cpu_scores(cores, boost_ghz, arch, power="desktop"):
    """single = boost clock x architecture factor
    multi  = single x effective_cores^0.9 x power factor
    Hybrid chips count their (unknown share of) efficiency cores at reduced weight."""
    ipc, hybrid = _arch_table().get(arch, (0.85, False))
    sf, mf = _POWER.get(power, (1.0, 1.0))
    single = boost_ghz * ipc
    eff_cores = cores * (0.7 if hybrid else 1.0)
    return round(single * sf, 3), round(single * eff_cores ** 0.9 * mf, 2)


def _guess_laptop_cpu(name):
    """Estimate (cores, boost, arch, power) for laptop CPUs missing from the table."""
    n = name.lower()
    suffix_power = lambda s: "hx" if "hx" in s else "h" if "h" in s else "u"
    m = re.search(r"core\s+i([3579])[- ](\d{4,5})([a-z]*)", n)
    if m:
        tier, num, power = int(m.group(1)), m.group(2), suffix_power(m.group(3))
        gen = int(num[:2]) if len(num) == 5 else int(num[0])
        arch = {14: "Raptor Lake Refresh", 13: "Raptor Lake", 12: "Alder Lake"}.get(gen, "Tiger Lake")
        cores = ({3: 6, 5: 10, 7: 10, 9: 14} if power == "u" else {3: 6, 5: 10, 7: 14, 9: 24})[tier]
        return cores, {3: 4.4, 5: 4.6, 7: 5.0, 9: 5.4}[tier], arch, power
    m = re.search(r"core\s+ultra\s+x?([579])\s+(\d)\d{2}([a-z]*)", n)
    if m:
        tier, series, suf = int(m.group(1)), m.group(2), m.group(3)
        arch = ("Lunar Lake" if "v" in suf else "Panther Lake" if series == "3"
                else "Arrow Lake" if series == "2" else "Meteor Lake")
        return {5: 12, 7: 16, 9: 16}[tier], {5: 4.5, 7: 4.9, 9: 5.1}[tier], arch, suffix_power(suf)
    m = re.search(r"core\s+([357])\s+\d{3}([a-z]*)", n)  # Intel "Core 7 240H" naming
    if m:
        tier, power = int(m.group(1)), suffix_power(m.group(2))
        return {3: 6, 5: 8, 7: 10}[tier], {3: 4.5, 5: 4.8, 7: 5.2}[tier], "Raptor Lake", power
    m = re.search(r"ryzen\s+(ai\s+)?([3579])\s+(?:hx\s+)?(\d)\d(\d)\d?\s*([a-z]*)", n)
    if m:
        ai, tier, first, third, power = m.group(1), int(m.group(2)), m.group(3), m.group(4), suffix_power(m.group(5))
        if ai or first == "9":
            arch = "Zen 5"
        elif first == "8" or third == "4":
            arch = "Zen 4"
        elif third in "35":
            arch = "Zen 3"
        else:
            arch = "Zen 2"
        cores = {3: 4, 5: 6, 7: 8, 9: 16 if power == "hx" else 8}[tier]
        return cores, {3: 4.1, 5: 4.5, 7: 5.0, 9: 5.2}[tier], arch, power
    if re.search(r"celeron|pentium|athlon|mediatek|\bn\d{3}\b", n):
        return 4, 3.2, "Low Power", "u"
    return None


def _guess_igpu(name, arch, power, cores):
    """Integrated GPU for an estimated laptop CPU, from its architecture and model."""
    n = name.lower()
    if "ryzen" in n:
        if arch == "Zen 5":
            return "Radeon 880M"
        if arch == "Zen 4":
            return "Radeon 780M" if cores >= 8 else "Radeon 760M"
        return "Radeon Vega" if arch in ("Zen 3", "Zen 3+") else "Radeon Basic"
    if arch == "Meteor Lake":
        return "Arc Meteor Lake" if power == "h" else "Intel Graphics"
    if arch == "Lunar Lake":
        return "Arc 130V"
    if arch == "Arrow Lake":
        return "Intel Graphics"
    if power == "u" and arch != "Low Power" and re.search(r"i[57]", n):
        return "Iris Xe"
    return "UHD Graphics"


def match_laptop_cpu(name):
    """Return CPU info for a laptop CPU name, from the table or a model-number estimate."""
    row, method = match(name, _laptop_cpu_rows())
    if row:
        cores, boost, arch, power, chip, igpu = (row["cores"], row["boost_ghz"], row["arch"],
                                                 row["power"], row["chip"], row["igpu"] or None)
    else:
        guess = _guess_laptop_cpu(name)
        if not guess:
            return None
        cores, boost, arch, power = guess
        chip, method, igpu = name, "estimated", _guess_igpu(name, arch, power, cores)
    single, multi = cpu_scores(cores, boost, arch, power)
    return {"chip": chip, "arch": arch, "power": power, "cores": cores, "single": single,
            "multi": multi, "igpu": igpu, "match": method}
