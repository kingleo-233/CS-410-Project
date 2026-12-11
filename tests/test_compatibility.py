import unittest

from engine.compatibility import check


def parts(**over):
    base = {
        "cpu": {"socket": "AM5", "tdp": 65, "igpu": None},
        "gpu": {"power_w": 200, "length_mm": 300, "recommended_psu_w": 650},
        "motherboard": {"socket": "AM5", "ddr": "DDR5", "form_factor": "ATX"},
        "memory": {"ddr": "DDR5"},
        "storage": {"capacity_gb": 1000},
        "psu": {"wattage": 750, "form": "ATX"},
        "case": {"max_board": "ATX", "psu_form": "ATX", "max_gpu_mm": 360},
        "cooler": {"sockets": ["AM4", "AM5"], "max_tdp": 160, "liquid": False, "low_profile": False},
    }
    for k, v in over.items():
        base[k] = v if v is None else {**base[k], **v}
    return base


class CompatibilityTest(unittest.TestCase):
    def test_valid_build_passes(self):
        self.assertEqual(check(parts()), [])

    def test_socket_mismatch(self):
        self.assertTrue(any("socket" in p for p in check(parts(motherboard={"socket": "LGA1700"}))))

    def test_memory_generation(self):
        self.assertTrue(any("DDR4" in p for p in check(parts(memory={"ddr": "DDR4"}))))

    def test_board_too_big_for_case(self):
        self.assertTrue(check(parts(case={"max_board": "Micro ATX"})))

    def test_gpu_too_long(self):
        self.assertTrue(any("longer" in p for p in check(parts(gpu={"length_mm": 400}))))

    def test_unknown_gpu_length_is_not_an_error(self):
        self.assertEqual(check(parts(gpu={"length_mm": None})), [])

    def test_psu_too_small(self):
        self.assertTrue(any("power supply" in p for p in check(parts(psu={"wattage": 450}))))

    def test_sfx_case_needs_sfx_psu(self):
        self.assertTrue(check(parts(case={"psu_form": "SFX"})))

    def test_cooler_socket_and_tdp(self):
        self.assertTrue(check(parts(cooler={"sockets": ["LGA1700"]})))
        self.assertTrue(check(parts(cpu={"tdp": 170})))

    def test_no_graphics_at_all(self):
        self.assertTrue(check(parts(gpu=None)))
        self.assertEqual(check(parts(gpu=None, cpu={"igpu": {"chip": "Radeon 760M", "score": 7}})), [])


if __name__ == "__main__":
    unittest.main()
