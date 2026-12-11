"""Write the product catalog dataset (data/catalog/*.json) from pipeline/catalog.py.

Each product is stored the way a store listing would look (title, price, rating, spec attributes),
so spec extraction has real titles to parse.

    python -m pipeline.make_catalog
"""
import urllib.parse
import zlib

from .common import CATALOG_DIR, write_json
from .catalog import CATALOG

NOTE = "Products in Best Buy title format, December 2026 prices."


def product(entry):
    name, price, rating, count = entry[:4]
    details = entry[4] if len(entry) > 4 else {}
    model = name.split(" - ")[1] if " - " in name else name
    return {
        "sku": 9_000_000 + zlib.crc32(name.encode()) % 1_000_000, "name": name,
        "salePrice": price, "regularPrice": price, "manufacturer": name.split(" - ")[0],
        "customerReviewAverage": rating, "customerReviewCount": count, "onlineAvailability": True,
        # a Best Buy search link for the model, not a specific listing
        "url": "https://www.bestbuy.com/site/searchpage.jsp?st=" + urllib.parse.quote(model),
        "image": None, "details": [{"name": k, "value": v} for k, v in details.items()],
    }


def main():
    for cat, entries in CATALOG.items():
        write_json(CATALOG_DIR / f"{cat}.json", {"category": cat, "note": NOTE,
                                            "fetched_at": "2026-12", "products": [product(e) for e in entries]})
        print(f"  {cat:15s} {len(entries):3d} products")


if __name__ == "__main__":
    main()
