"""Compatibility rules for desktop builds. check(build) returns a list of problems (empty = OK)."""

BOARD_RANK = {"Mini ITX": 1, "Micro ATX": 2, "ATX": 3}


def required_psu_watts(cpu, gpu):
    gpu_w = gpu["power_w"] if gpu else 0
    need = 1.3 * (cpu["tdp"] + gpu_w + 75)
    if gpu and gpu.get("recommended_psu_w"):
        need = max(need, gpu["recommended_psu_w"])
    return need


def check(parts):
    """parts: dict with cpu, gpu (or None), motherboard, memory, storage, psu, case, cooler."""
    cpu, gpu, mb, ram = parts["cpu"], parts.get("gpu"), parts["motherboard"], parts["memory"]
    psu, case, cooler = parts["psu"], parts["case"], parts["cooler"]
    problems = []
    if cpu["socket"] != mb["socket"]:
        problems.append(f"CPU socket {cpu['socket']} does not match motherboard socket {mb['socket']}")
    if ram["ddr"] != mb["ddr"]:
        problems.append(f"{ram['ddr']} memory does not fit a {mb['ddr']} motherboard")
    if BOARD_RANK[mb["form_factor"]] > BOARD_RANK[case["max_board"]]:
        problems.append(f"{mb['form_factor']} motherboard does not fit a {case['max_board']} case")
    if gpu is None and not cpu.get("igpu"):
        problems.append("CPU has no integrated graphics and the build has no graphics card")
    if gpu and gpu.get("length_mm") and case.get("max_gpu_mm") and gpu["length_mm"] > case["max_gpu_mm"]:
        problems.append(f"graphics card ({gpu['length_mm']} mm) is longer than the case allows ({case['max_gpu_mm']} mm)")
    if cpu["socket"] not in cooler["sockets"]:
        problems.append(f"cooler does not support socket {cpu['socket']}")
    if cooler["max_tdp"] < cpu["tdp"]:
        problems.append(f"cooler is rated for {cooler['max_tdp']} W but the CPU needs {cpu['tdp']} W")
    if psu["wattage"] < required_psu_watts(cpu, gpu):
        problems.append(f"{psu['wattage']} W power supply is below the {required_psu_watts(cpu, gpu):.0f} W needed")
    if case["psu_form"] == "SFX" and psu["form"] != "SFX":
        problems.append("this small case needs an SFX power supply")
    return problems
