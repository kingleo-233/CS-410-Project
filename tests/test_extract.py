import unittest

from pipeline.extract_specs import extract_cpu, extract_gpu, extract_laptop, extract_memory, extract_motherboard
from pipeline.match_benchmarks import match_gpu


def prod(name, **details):
    return {"name": name, "sku": 1, "salePrice": 100, "details": [{"name": k, "value": v} for k, v in details.items()]}


class ExtractTest(unittest.TestCase):
    def test_laptop_title(self):
        s, _ = extract_laptop(prod('ASUS - ROG Strix G16 16" 165Hz FHD+ Gaming Laptop - Intel Core i7-13650HX - '
                                   '16GB DDR5 Memory - NVIDIA GeForce RTX 4060 8GB - 1TB SSD - Eclipse Gray'))
        self.assertEqual(s["cpu"]["chip"], "Core i7-13650HX")
        self.assertEqual(s["gpu"]["chip"], "GeForce RTX 4060")
        self.assertTrue(s["gpu"]["dedicated"])
        self.assertEqual((s["ram_gb"], s["storage_gb"], s["screen_in"], s["refresh_hz"]), (16, 1000, 16.0, 165.0))

    def test_laptop_weight_from_attributes(self):
        s, _ = extract_laptop(prod('Apple - MacBook Air 13-inch Laptop - M3 chip - 16GB Memory - 256GB SSD',
                                   **{"Product Weight": "2.7 pounds"}))
        self.assertAlmostEqual(s["weight_kg"], 1.22, places=2)
        self.assertEqual(s["gpu"]["chip"], "Apple M3")

    def test_cpu(self):
        s, _ = extract_cpu(prod("AMD - Ryzen 7 9700X 8-Core - 16-Thread 3.8 GHz (5.5 GHz Max Boost) Socket AM5 "
                                "Unlocked Desktop Processor"))
        self.assertEqual((s["socket"], s["cores"], s["boost_ghz"], s["arch"]), ("AM5", 8, 5.5, "Zen 5"))
        s, _ = extract_cpu(prod("Intel - Core i5-12400F 12th Gen 6-Core 12-Thread - 2.5GHz (4.4GHz Turbo) "
                                "Socket LGA1700 Desktop Processor"))
        self.assertEqual((s["socket"], s["arch"], s["igpu"]), ("LGA1700", "Alder Lake", None))

    def test_motherboard_ddr_from_title(self):
        s, _ = extract_motherboard(prod("MSI - PRO B760M-A WIFI DDR4 (Socket LGA 1700) Intel B760 Micro ATX Motherboard"))
        self.assertEqual((s["socket"], s["ddr"], s["form_factor"]), ("LGA1700", "DDR4", "Micro ATX"))

    def test_memory_kit(self):
        s, _ = extract_memory(prod("CORSAIR - VENGEANCE RGB 32GB (2x16GB) DDR5 6000MHz C36 UDIMM Desktop Memory"))
        self.assertEqual((s["capacity_gb"], s["modules"], s["ddr"]), (32, 2, "DDR5"))
        self.assertIsNone(extract_memory(prod("Kingston - 16GB (2x8GB) DDR5 4800MHz SODIMM Laptop Memory"))[0])

    def test_gpu_card(self):
        s, _ = extract_gpu(prod("ASUS - Prime NVIDIA GeForce RTX 5070 Ti 16GB GDDR7 PCI Express 5.0 Graphics Card",
                                **{"Graphics Card Length": "304 millimeters"}))
        self.assertEqual((s["chipset"], s["length_mm"]), ("GeForce RTX 5070 Ti", 304))

    def test_strict_gpu_matching(self):
        self.assertEqual(match_gpu("GeForce RTX 4070 Ti SUPER", "desktop")["chip"], "GeForce RTX 4070 Ti SUPER")
        self.assertIsNone(match_gpu("Radeon HD 6850", "desktop"))  # must not become RX 6800-class
        self.assertIsNone(match_gpu("GeForce GTX 1060", "desktop"))


if __name__ == "__main__":
    unittest.main()
