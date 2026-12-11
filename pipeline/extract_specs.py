"""Text mining: extract structured specs from Best Buy product titles and spec attributes.

Best Buy's `details` attributes are inconsistent between items, so every field is read
from the attributes first and from the product title as a fallback. Each extractor
returns a dict of specs, or None when a field the recommender needs can't be found
(such items are dropped and counted in the build report).
"""
import re

from .match_benchmarks import cpu_scores, match_gpu, match_laptop_cpu

# ---------------------------------------------------------------- helpers


def details(product):
    """Best Buy `details` list -> {lowercase attribute name: value}."""
    return {d["name"].lower(): d.get("value") for d in product.get("details") or [] if d.get("name")}


def detail(product, *keywords):
    """First attribute value whose name contains every keyword."""
    for name, value in details(product).items():
        if all(k in name for k in keywords) and value:
            return str(value)
    return None


def first(pattern, text, group=1, flags=re.I):
    m = re.search(pattern, text or "", flags)
    return m.group(group) if m else None


def number(text):
    m = re.search(r"\d+(?:\.\d+)?", text or "")
    return float(m.group()) if m else None


def to_mm(text):
    v = number(text)
    if v is None:
        return None
    return round(v * 25.4) if re.search(r"inch|\bin\b|\"", text, re.I) else round(v)


def to_kg(text):
    v = number(text)
    if v is None:
        return None
    return round(v * 0.4536, 2) if re.search(r"pound|lb", text, re.I) else round(v, 2)


def gb(value, unit):
    return int(float(value) * 1000) if unit.upper() == "TB" else int(float(value))


def base(product):
    return {
        "sku": product.get("sku"), "name": product["name"], "price": product.get("salePrice"),
        "brand": product.get("manufacturer") or product["name"].split(" - ")[0],
        "rating": product.get("customerReviewAverage"),
        "rating_count": product.get("customerReviewCount") or 0,
        "url": product.get("url"), "image": product.get("image"),
    }


SOCKET_RE = r"Socket\s*(AM[45]|LGA\s?\d{4})"


def norm_socket(s):
    return s.upper().replace(" ", "") if s else None


# ---------------------------------------------------------------- laptops

LAPTOP_CPU_PATTERNS = [
    r"Intel\s+Core\s+Ultra\s+X?\d\s+\d{3}[A-Z]{0,2}",
    r"Intel\s+Core\s+i[3579][- ]\d{4,5}[A-Z]{0,2}",
    r"Intel\s+Core\s+[3579]\s+\d{3}[A-Z]{0,2}",
    r"(?:AMD\s+)?Ryzen\s+AI\s+\d\s+(?:HX\s+)?\d{3}",
    r"(?:AMD\s+)?Ryzen\s+\d\s+\d{4}[A-Z]{0,2}",
    r"(?:AMD\s+)?Ryzen\s+\d\s+\d{3}\b",  # 2025+ naming, e.g. Ryzen 7 260
    r"(?:M[1-9]|A\d{2})(?:\s+(?:Pro|Max))?(?=\s+chip)",
    r"Snapdragon\s+X2?\s*(?:Elite|Plus)?",
    r"Intel\s+Core\s+i3[- ]N\d{3}",
    r"Intel\s+(?:Celeron|Pentium)\s+\w+|Intel\s+N\d{3}",
]
LAPTOP_GPU_PATTERNS = [
    r"GeForce\s+RTX\s*\d{4}(?:\s*Ti)?",
    r"GeForce\s+GTX\s*\d{4}(?:\s*Ti)?",
    r"Radeon\s+RX\s*\d{4}[A-Z]{0,2}",
]


def laptop_cpu_text(text):
    for pat in LAPTOP_CPU_PATTERNS:
        m = re.search(pat, text, re.I)
        if m:
            s = m.group()
            return "Apple " + s if re.match(r"(M|A1)\d", s) else s
    return None


def display_score(name, product):
    """0-1 display quality from resolution, panel type and refresh rate."""
    text = name + " " + (detail(product, "resolution") or "") + " " + (detail(product, "display type") or "")
    res = detail(product, "resolution")
    pixels = None
    if res and re.search(r"(\d{3,4})\s*x\s*(\d{3,4})", res):
        w, h = map(int, re.search(r"(\d{3,4})\s*x\s*(\d{3,4})", res).groups())
        pixels = w * h
    elif re.search(r"\b(UHD|4K)\b", text, re.I):
        pixels = 3840 * 2400
    elif re.search(r"\b(3K|2\.8K|2\.5K|2\.2K|QHD\+?|WQXGA|2K)\b", text, re.I):
        pixels = 2560 * 1600
    elif re.search(r"\b(FHD\+?|Full HD|WUXGA|1080p)\b", text, re.I):
        pixels = 1920 * 1080
    elif "apple" in name.lower() or "macbook" in name.lower():
        pixels = 2560 * 1664  # Retina displays
    score = 0.2 if pixels is None else 0.2 + 0.5 * min(1, max(0, (pixels - 1366 * 768) / (3840 * 2400 - 1366 * 768)))
    if re.search(r"OLED", text, re.I):
        score += 0.2
    hz = number(detail(product, "refresh")) or number(first(r"(\d{2,3})\s*Hz", name))
    if hz and hz >= 120:
        score += 0.1 + (0.05 if hz >= 165 else 0)
    return round(min(1.0, score), 3), hz


def extract_laptop(p):
    name = p["name"]
    out = base(p)
    cpu_text = detail(p, "processor model") or laptop_cpu_text(name)
    cpu = match_laptop_cpu(cpu_text) if cpu_text else None
    if not cpu:
        return None, "cpu"
    gpu_text = None
    for pat in LAPTOP_GPU_PATTERNS:
        gpu_text = first(f"({pat})", name) or first(f"({pat})", detail(p, "graphics") or "")
        if gpu_text:
            break
    gpu = match_gpu(gpu_text, "laptop") if gpu_text else None
    dedicated = gpu is not None
    if not gpu:
        gpu = match_gpu(cpu["igpu"], "integrated") if cpu.get("igpu") else None
    if not gpu:
        gpu = {"chip": "Integrated graphics", "score": 2.0, "match": "default"}
    ram = number(detail(p, "system memory")) or number(
        first(r"(\d{1,3})\s*GB\s+(?:(?:LP)?DDR\d\w*\s+|Unified\s+)?(?:Memory|RAM)\b", name))
    st = re.search(r"(\d+(?:\.\d+)?)\s*(TB|GB)\s+(?:SSD|eMMC|Solid State|Storage|UFS)", name, re.I)
    storage = gb(*st.groups()) if st else number(detail(p, "solid state drive capacity"))
    screen = number(detail(p, "screen size")) or number(
        first(r"(\d{2}(?:\.\d)?)\s*(?:\"|”|-inch|\s?inch|in\b)", name))
    if not (ram and storage and screen):
        return None, "ram/storage/screen"
    disp, hz = display_score(name, p)
    weight = to_kg(detail(p, "product weight") or "")
    out.update({
        "kind": "laptop", "cpu": cpu, "gpu": {**gpu, "dedicated": dedicated},
        "ram_gb": int(ram), "storage_gb": int(storage), "screen_in": screen, "refresh_hz": hz,
        "oled": bool(re.search("OLED", name + (detail(p, "display type") or ""), re.I)),
        "touch": bool(re.search(r"touch", name, re.I)), "weight_kg": weight, "display": disp,
    })
    return out, None


# ---------------------------------------------------------------- desktop parts


def cpu_arch(name):
    n = name.lower()
    if re.search(r"core\s+ultra\s+[579]\s+2\d\d", n):
        return "Arrow Lake"
    m = re.search(r"core\s+i[3579][- ](1[234])\d{3}", n)
    if m:
        return {"12": "Alder Lake", "13": "Raptor Lake", "14": "Raptor Lake Refresh"}[m.group(1)]
    m = re.search(r"ryzen\s+[3579]\s+(\d)\d{3}", n)
    if m:
        return {"9": "Zen 5", "8": "Zen 4", "7": "Zen 4", "5": "Zen 3"}.get(m.group(1))
    return None


def cpu_igpu(name):
    """Integrated graphics of a desktop CPU (benchmark chip name), or None."""
    n = name.lower()
    m = re.search(r"radeon\s+(\d{3}m)", n)
    if m:
        return "Radeon " + m.group(1).upper()
    model = first(r"(Ryzen\s+[3579]\s+\d{4}\w*|Core\s+(?:Ultra\s+[579]\s+\d{3}\w*|i[3579][- ]\d{4,5}\w*))", name) or ""
    if model.upper().endswith(("F", "KF")):
        return None
    if model.lower().startswith("ryzen"):
        digits = first(r"(\d{4})", model)
        if digits and digits[0] == "5":
            return "Radeon Vega" if model.upper().endswith("G") else None
        return "Radeon Basic"
    if "ultra" in model.lower():
        return "Intel Graphics"
    return "UHD Graphics" if model else None


def extract_cpu(p):
    name, out = p["name"], base(p)
    socket = norm_socket(detail(p, "socket") or first(SOCKET_RE, name))
    cores = number(first(r"(\d+)-Core", name)) or number(detail(p, "number of cores"))
    boost = number(first(r"\(([\d.]+)\s*GHz\s*(?:Max\s*Boost|Turbo)", name)) or number(
        detail(p, "boost")) or number(first(r"([\d.]+)\s*GHz", name))
    arch = cpu_arch(name)
    if not (socket and cores and boost and arch):
        return None, "socket/cores/clock/arch"
    tdp = number(detail(p, "thermal design power")) or (125 if re.search(r"\d{3,5}K|X3D|\d{4}X\b", name) else 65)
    single, multi = cpu_scores(int(cores), boost, arch)
    igpu_chip = cpu_igpu(name)
    igpu = match_gpu(igpu_chip, "integrated") if igpu_chip else None
    out.update({"type": "cpu", "socket": socket, "cores": int(cores), "boost_ghz": boost, "arch": arch,
                "tdp": int(tdp), "single": single, "multi": multi, "igpu": igpu})
    return out, None


GPU_CHIP_RE = r"((?:GeForce\s+RTX|GeForce\s+GTX|Radeon\s+RX|Arc)\s*[A-Z]?\d{3,4}(?:\s*(?:Ti|SUPER|XTX|XT|GRE))*)"


def extract_gpu(p):
    name, out = p["name"], base(p)
    chip = first(GPU_CHIP_RE, name)
    bench = match_gpu(chip, "desktop") if chip else None
    if not bench:
        return None, "chipset"
    out.update({"type": "gpu", "chipset": bench["chip"], "score": bench["score"], "power_w": bench["power_w"],
                "match": bench["match"], "vram_gb": number(first(r"(\d+)\s*GB", name)),
                "length_mm": to_mm(detail(p, "length") or ""),
                "recommended_psu_w": number(detail(p, "recommended power supply"))})
    return out, None


def board_size(text):
    t = text.lower()
    if re.search(r"mini[\s-]?itx", t):
        return "Mini ITX"
    if re.search(r"micro[\s-]?atx|matx|microatx", t):
        return "Micro ATX"
    if re.search(r"\b(e-?atx|atx)\b", t):
        return "ATX"
    return None


SOCKET_DDR = {"AM5": "DDR5", "LGA1851": "DDR5", "AM4": "DDR4"}


def extract_motherboard(p):
    name, out = p["name"], base(p)
    socket = norm_socket(detail(p, "socket") or first(SOCKET_RE, name))
    form = board_size(detail(p, "form factor") or name)
    ddr = first(r"(DDR[45])", detail(p, "memory type") or name) or SOCKET_DDR.get(socket)
    if not (socket and form and ddr):
        return None, "socket/form factor/memory type"
    out.update({"type": "motherboard", "socket": socket, "form_factor": form, "ddr": ddr.upper()})
    return out, None


def extract_memory(p):
    name, out = p["name"], base(p)
    if re.search(r"SO-?DIMM|laptop", name, re.I):
        return None, "laptop memory"
    kit = re.search(r"(\d+)\s*GB\s*\((\d)\s*x\s*(\d+)\s*GB\)", name, re.I)
    ddr = first(r"(DDR[45])", name)
    if not (kit and ddr):
        return None, "capacity/generation"
    out.update({"type": "memory", "capacity_gb": int(kit.group(1)), "modules": int(kit.group(2)),
                "ddr": ddr.upper(), "speed_mhz": number(first(r"(\d{4})\s*MHz", name))})
    return out, None


def extract_storage(p):
    name, out = p["name"], base(p)
    if re.search(r"external|portable", name, re.I):
        return None, "external drive"
    cap = re.search(r"(\d+(?:\.\d+)?)\s*(TB|GB)", name, re.I)
    if not cap:
        return None, "capacity"
    out.update({"type": "storage", "capacity_gb": gb(*cap.groups()), "nvme": bool(re.search("NVMe", name, re.I))})
    return out, None


def extract_psu(p):
    name, out = p["name"], base(p)
    watts = number(first(r"(\d{3,4})\s*W(?:att)?\b", name)) or number(detail(p, "wattage"))
    if not watts:
        return None, "wattage"
    out.update({"type": "psu", "wattage": int(watts), "form": "SFX" if re.search(r"\bSFX", name) else "ATX",
                "efficiency": (first(r"80 PLUS (\w+)", name) or "").lower() or None})
    return out, None


def extract_case(p):
    name, out = p["name"], base(p)
    size = board_size(detail(p, "form factor") or name)
    if not size:
        return None, "board size"
    out.update({"type": "case", "max_board": size, "psu_form": "SFX" if size == "Mini ITX" else "ATX",
                "max_gpu_mm": to_mm(detail(p, "graphics card length") or detail(p, "gpu length") or "")})
    return out, None


def extract_cooler(p):
    name, out = p["name"], base(p)
    sockets_text = detail(p, "socket")
    sockets = sorted({norm_socket(s) for s in re.findall(r"AM[45]|LGA\s?\d{4}", sockets_text or "")})
    assumed = not sockets
    if assumed:  # most current coolers ship with AM4/AM5/LGA1700 brackets
        sockets = ["AM4", "AM5", "LGA1700"]
    liquid = bool(re.search(r"liquid|AIO", name, re.I))
    if liquid:
        max_tdp = 280 if re.search(r"360|420", name) else 220
    elif re.search(r"low profile", name, re.I):
        max_tdp = 95
    elif re.search(r"dual tower|NH-D15", name, re.I):
        max_tdp = 230
    else:
        max_tdp = 160
    out.update({"type": "cooler", "sockets": sockets, "sockets_assumed": assumed, "liquid": liquid,
                "max_tdp": max_tdp, "low_profile": bool(re.search(r"low profile", name, re.I))})
    return out, None


def extract_monitor(p):
    out = base(p)
    disp, hz = display_score(p["name"], p)
    out.update({"type": "monitor", "display": disp, "refresh_hz": hz,
                "size_in": number(first(r"(\d{2}(?:\.\d)?)\s*(?:\"|-inch|inch)", p["name"]))})
    return out, None


def extract_keyboard_mouse(p):
    out = base(p)
    out["type"] = "keyboard_mouse"
    return out, None


EXTRACTORS = {
    "laptop": extract_laptop, "cpu": extract_cpu, "gpu": extract_gpu, "motherboard": extract_motherboard,
    "memory": extract_memory, "storage": extract_storage, "psu": extract_psu, "case": extract_case,
    "cooler": extract_cooler, "monitor": extract_monitor, "keyboard_mouse": extract_keyboard_mouse,
}
