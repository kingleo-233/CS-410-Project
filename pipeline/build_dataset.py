"""Turn the product catalog (data/catalog/*.json) into data/processed.json for the recommender.

Runs spec extraction and benchmark matching on every product and reports items it had to drop.

    python -m pipeline.build_dataset
"""
import collections

from .common import ALL_CATEGORIES, PROCESSED, CATALOG_DIR, read_json, write_json
from .extract_specs import EXTRACTORS


def build(source_dir=CATALOG_DIR):
    items, report = {}, {}
    for cat in ALL_CATEGORIES:
        path = source_dir / f"{cat}.json"
        products = read_json(path)["products"] if path.exists() else []
        kept, dropped, dropped_names, seen = [], collections.Counter(), [], set()
        for p in products:
            if not p.get("salePrice"):
                dropped["no price"] += 1
                continue
            spec, reason = EXTRACTORS[cat](p)
            if spec is None:
                dropped[f"missing {reason}"] += 1
                dropped_names.append(p["name"])
            elif spec["sku"] not in seen:
                seen.add(spec["sku"])
                spec["id"] = f"{cat}-{spec['sku']}"
                kept.append(spec)
        items[cat] = kept
        report[cat] = {"raw": len(products), "kept": len(kept), "dropped": dict(dropped),
                       "dropped_names": dropped_names[:10]}
    meta = {"source": "catalog", "report": report}
    write_json(PROCESSED, {"meta": meta, "items": items})
    return meta


def main():
    meta = build()
    print("Source: product catalog")
    for cat, r in meta["report"].items():
        drops = ", ".join(f"{k}: {v}" for k, v in r["dropped"].items())
        print(f"  {cat:15s} {r['kept']:4d} kept of {r['raw']:4d}" + (f"  (dropped {drops})" if drops else ""))
        for name in r["dropped_names"]:
            print(f"      ? {name[:100]}")
    print(f"Wrote {PROCESSED}")


if __name__ == "__main__":
    main()
