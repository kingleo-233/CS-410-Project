"""End-to-end checks on the product catalog (rebuilt into a temp file so data/processed.json is untouched)."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import engine.data
import pipeline.build_dataset as bd
from engine.compatibility import check
from engine.profiles import USE_CASES
from engine.ranker import candidates, recommend


class RecommendTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.tmp.name) / "processed.json"
        cls.patches = [mock.patch.object(bd, "PROCESSED", cls.path), mock.patch.object(engine.data, "PROCESSED", cls.path)]
        for p in cls.patches:
            p.start()
        bd.build()

    @classmethod
    def tearDownClass(cls):
        for p in cls.patches:
            p.stop()
        cls.tmp.cleanup()

    def test_budget_and_compatibility_across_grid(self):
        for budget in (500, 900, 1400, 2200, 3500):
            for use in USE_CASES:
                cands, _ = candidates(budget, use)
                for c in cands:
                    self.assertLessEqual(c["price"], budget, c["name"])
                    if c["kind"] == "desktop":
                        self.assertEqual(check(c["_parts"]), [], c["name"])

    def test_portable_excludes_desktops(self):
        r = recommend(1500, "office", portable=True)
        self.assertTrue(r["results"])
        self.assertTrue(all(x["kind"] == "laptop" for x in r["results"]))

    def test_peripherals_added_unless_owned(self):
        with_p = [x for x in recommend(1500, "gaming")["results"] if x["kind"] == "desktop"]
        without = [x for x in recommend(1500, "gaming", own_peripherals=True)["results"] if x["kind"] == "desktop"]
        self.assertTrue(any(p["type"] == "monitor" for p in with_p[0]["parts"]))
        self.assertFalse(any(p["type"] == "monitor" for p in without[0]["parts"]))

    def test_brand_preference_lifts_brand(self):
        r = recommend(1500, "office", portable=True, brand="Apple")
        self.assertEqual(r["results"][0]["name"].split(" - ")[0], "Apple")

    def test_scores_in_range_and_sorted(self):
        res = recommend(1800, "creative")["results"]
        totals = [x["scores"]["total"] for x in res]
        self.assertEqual(totals, sorted(totals, reverse=True))
        for x in res:
            for v in x["scores"].values():
                self.assertTrue(0 <= v <= 1)

    def _all(self, budget, use, prefs):
        cands, _ = candidates(budget, use, prefs=prefs)
        return cands

    def test_form_filter(self):
        self.assertTrue(all(c["kind"] == "laptop" for c in self._all(2000, "gaming", {"form": "laptop"})))
        self.assertTrue(all(c["kind"] == "desktop" for c in self._all(2000, "gaming", {"form": "desktop"})))

    def test_hardware_filters_apply_to_laptops_and_builds(self):
        cands = self._all(2500, "creative", {"min_ram": "32", "min_storage": "1000", "cpu_brand": "amd", "gpu": "nvidia"})
        self.assertTrue(any(c["kind"] == "laptop" for c in cands) and any(c["kind"] == "desktop" for c in cands))
        for c in cands:
            if c["kind"] == "desktop":
                parts = c["_parts"]
                self.assertGreaterEqual(parts["memory"]["capacity_gb"], 32)
                self.assertGreaterEqual(parts["storage"]["capacity_gb"], 1000)
                self.assertTrue(parts["cpu"]["name"].startswith("AMD"))
                self.assertIn("GeForce", parts["gpu"]["chipset"])
            else:
                self.assertIn("Ryzen", c["specs"]["CPU"])
                self.assertIn("GeForce", c["specs"]["Graphics"])
                self.assertGreaterEqual(int(c["specs"]["Memory"].split()[0]), 32)

    def test_dedicated_gpu_excludes_integrated_builds(self):
        for c in self._all(1500, "office", {"gpu": "dedicated"}):
            if c["kind"] == "desktop":
                self.assertIsNotNone(c["_parts"]["gpu"])
            else:
                self.assertNotIn("integrated", c["specs"]["Graphics"].lower())

    def test_laptop_only_filters(self):
        cands = self._all(3000, "office", {"os": "macos"})
        self.assertTrue(cands)
        self.assertTrue(all(c["kind"] == "laptop" and c["brand"] == "Apple" for c in cands))
        light = self._all(2000, "office", {"max_weight": "3", "oled": "on", "screen": "compact"})
        self.assertTrue(light)
        for c in light:  # laptop-only filters hide desktop builds
            self.assertEqual(c["kind"], "laptop")
            self.assertIn("OLED", c["specs"]["Screen"])
            self.assertLessEqual(float(c["specs"]["Weight"].split()[0]), 3)

    def test_priority_changes_ranking(self):
        perf = recommend(2000, "gaming", prefs={"priority": "performance"})
        value = recommend(2000, "gaming", prefs={"priority": "value"})
        self.assertGreater(perf["score_weights"]["performance"], value["score_weights"]["performance"])
        self.assertGreaterEqual(perf["results"][0]["scores"]["performance"], value["results"][0]["scores"]["performance"])

    def test_invalid_prefs_are_ignored(self):
        r = recommend(1500, "office", prefs={"min_ram": "999", "cpu_brand": "ibm", "priority": "nope"})
        self.assertEqual(r["filters"], [])
        self.assertEqual(r["priority"], "balanced")
        self.assertTrue(r["results"])

    def test_top_results_use_most_of_the_budget(self):
        for budget, use in ((900, "office"), (1500, "gaming"), (2500, "creative")):
            top = recommend(budget, use)["results"][:3]
            for x in top:
                self.assertGreaterEqual(x["price"], 0.85 * budget, x["name"])
                self.assertAlmostEqual(x["scores"]["budget"], min(1, x["price"] / budget), places=2)

    def test_api(self):
        from app import app
        c = app.test_client()
        self.assertEqual(c.get("/api/recommend?budget=abc").status_code, 400)
        self.assertEqual(c.get("/api/recommend?budget=1000&use_case=nope").status_code, 400)
        r = c.get("/api/recommend?budget=1000&use_case=office&portable=on")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json["results"])


if __name__ == "__main__":
    unittest.main()
