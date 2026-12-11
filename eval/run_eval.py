"""Evaluate the recommender over a grid of budgets x use cases x portability.

    python -m eval.run_eval                  # writes eval/results.md
    python -m eval.run_eval --make-template  # writes eval/relevance_template.csv to label by hand

Relevance labels: copy the template to eval/relevance_labels.csv and fill the
`relevance` column with 0 (bad), 1 (okay) or 2 (great). NDCG@5 is then reported for
the system and both baselines.
"""
import argparse
import csv
import math
import statistics as st
from pathlib import Path

from engine.compatibility import check
from engine.profiles import USE_CASES
from engine.ranker import baseline, candidates, diversify
from pipeline.common import DATA, read_json
from pipeline.extract_specs import extract_laptop
from pipeline.match_benchmarks import match_gpu

HERE = Path(__file__).parent
BUDGETS = [600, 900, 1300, 1800, 2500]
K = 5
LABEL_QUERIES = [(900, "office", False), (1300, "gaming", False), (1800, "creative", False),
                 (1300, "programming", False), (1300, "office", True)]


def grid():
    for b in BUDGETS:
        for u in USE_CASES:
            for portable in (False, True):
                yield b, u, portable


def qid(b, u, p):
    return f"{u}-{b}-{'portable' if p else 'any'}"


def rankings(b, u, p):
    cands, _ = candidates(b, u, portable=p)
    return {"system": diversify(cands, 10), "most_expensive": diversify(baseline(cands, "most_expensive"), 10),
            "gpu_only": diversify(baseline(cands, "gpu_only"), 10)}, cands


def ndcg(ranked_ids, labels, k=K):
    gains = [labels.get(i, 0) for i in ranked_ids[:k]]
    dcg = sum((2 ** g - 1) / math.log2(r + 2) for r, g in enumerate(gains))
    ideal = sorted(labels.values(), reverse=True)[:k]
    idcg = sum((2 ** g - 1) / math.log2(r + 2) for r, g in enumerate(ideal))
    return dcg / idcg if idcg else None


def extraction_accuracy():
    labels = read_json(DATA / "labels" / "extraction_labels.json")
    fields = ["cpu", "gpu", "ram_gb", "storage_gb", "screen_in", "refresh_hz"]
    correct = {f: 0 for f in fields}
    for row in labels["laptops"]:
        spec, _ = extract_laptop({"name": row["name"], "salePrice": 1, "sku": 0})
        got = {
            "cpu": spec["cpu"]["chip"] if spec else None,
            "gpu": spec["gpu"]["chip"] if spec else None,
            "ram_gb": spec and spec["ram_gb"], "storage_gb": spec and spec["storage_gb"],
            "screen_in": spec and spec["screen_in"], "refresh_hz": spec and spec["refresh_hz"],
        }
        for f in fields:
            exp, val = row[f], got[f]
            ok = (exp is None and val is None) or (exp is not None and val is not None and (
                str(exp).lower() in str(val).lower() if isinstance(exp, str) else float(exp) == float(val)))
            correct[f] += ok
    n = len(labels["laptops"])
    gpu_rows = labels["gpu_matching"]
    gpu_ok = sum((match_gpu(r["text"], r["variant"]) or {}).get("chip") == r["expected"] for r in gpu_rows)
    return {f: correct[f] / n for f in fields}, n, gpu_ok / len(gpu_rows), len(gpu_rows)


def make_template():
    path = HERE / "relevance_template.csv"
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["query", "item_id", "kind", "price", "name", "relevance"])
        for b, u, p in LABEL_QUERIES:
            ranks, _ = rankings(b, u, p)
            pooled = {}
            for lst in ranks.values():
                for c in lst[:K]:
                    pooled[c["id"]] = c
            for c in pooled.values():
                w.writerow([qid(b, u, p), c["id"], c["kind"], c["price"], c["name"], ""])
    print(f"Wrote {path}. Fill in relevance (0/1/2), save as eval/relevance_labels.csv, and rerun.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--make-template", action="store_true")
    args = ap.parse_args()
    if args.make_template:
        return make_template()

    rows, compat_fail, builds_checked = [], 0, 0
    agg = {m: {"perf": [], "value": [], "util": []} for m in ("system", "most_expensive", "gpu_only")}
    for b, u, p in grid():
        ranks, cands = rankings(b, u, p)
        for c in cands:
            if c["kind"] == "desktop":
                builds_checked += 1
                compat_fail += bool(check(c["_parts"]))
        sysr = ranks["system"]
        over = sum(c["price"] > b for c in sysr)
        top = sysr[0] if sysr else None
        rows.append({"query": qid(b, u, p), "n": len(cands), "over": over,
                     "laptops": sum(c["kind"] == "laptop" for c in sysr),
                     "desktops": sum(c["kind"] == "desktop" for c in sysr),
                     "top": top["name"] if top else "(none)", "top_price": top["price"] if top else None,
                     "util": top["price"] / b if top else None})
        for m, lst in ranks.items():
            if lst:
                agg[m]["perf"].append(st.mean(c["perf"] for c in lst[:K]))
                agg[m]["value"].append(st.mean(c["value"] for c in lst[:K]))
                agg[m]["util"].append(st.mean(c["price"] / b for c in lst[:K]))

    answered = [r for r in rows if r["n"]]
    compliance = 1 - sum(r["over"] for r in rows) / max(1, sum(r["laptops"] + r["desktops"] for r in rows))
    fields, n_lab, gpu_acc, n_gpu = extraction_accuracy()

    out = ["# Evaluation results", "",
           f"Grid: {len(BUDGETS)} budgets x "
           f"{len(USE_CASES)} use cases x portability on/off = {len(rows)} queries.", "",
           "## Automatic checks", "",
           "| Metric | Result |", "|---|---|",
           f"| Queries with at least one result | {len(answered)} / {len(rows)} |",
           f"| Budget compliance (shown results within budget) | {compliance:.1%} |",
           f"| Compatibility (all generated builds pass the checker) | {builds_checked - compat_fail} / {builds_checked} |",
           f"| Mean budget utilization of the #1 result | {st.mean(r['util'] for r in answered):.1%} |",
           f"| Spec extraction accuracy ({n_lab} hand-labeled titles) | " +
           ", ".join(f"{k} {v:.0%}" for k, v in fields.items()) + " |",
           f"| GPU benchmark matching accuracy ({n_gpu} labeled names, incl. look-alike traps) | {gpu_acc:.0%} |",
           "", "## System vs. baselines (mean over queries, top 5 results)", "",
           "| Method | Performance P | Value V | Price / budget |", "|---|---|---|---|"]
    for m, a in agg.items():
        out.append(f"| {m} | {st.mean(a['perf']):.3f} | {st.mean(a['value']):.3f} | {st.mean(a['util']):.1%} |")

    labels_path = HERE / "relevance_labels.csv"
    if labels_path.exists():
        labels = {}
        with open(labels_path) as f:
            for r in csv.DictReader(f):
                if r["relevance"].strip():
                    labels.setdefault(r["query"], {})[r["item_id"]] = int(r["relevance"])
        out += ["", f"## NDCG@{K} from hand labels", "", "| Query | system | most_expensive | gpu_only |", "|---|---|---|---|"]
        means = {m: [] for m in agg}
        for b, u, p in LABEL_QUERIES:
            q = qid(b, u, p)
            if q not in labels:
                continue
            ranks, _ = rankings(b, u, p)
            vals = {m: ndcg([c["id"] for c in lst], labels[q]) for m, lst in ranks.items()}
            for m, v in vals.items():
                if v is not None:
                    means[m].append(v)
            out.append(f"| {q} | " + " | ".join(f"{vals[m]:.3f}" if vals[m] is not None else "-" for m in agg) + " |")
        out.append("| **mean** | " + " | ".join(f"**{st.mean(v):.3f}**" if v else "-" for v in means.values()) + " |")
    else:
        out += ["", "_No relevance labels yet: run `python -m eval.run_eval --make-template` and label the file._"]

    out += ["", "## Per-query results", "", "| Query | Candidates | Shown (laptop/desktop) | Over budget | #1 result | #1 price |",
            "|---|---|---|---|---|---|"]
    for r in rows:
        price = f"${r['top_price']:,.0f}" if r["top_price"] else "-"
        out.append(f"| {r['query']} | {r['n']} | {r['laptops']}/{r['desktops']} | {r['over']} | {r['top'][:60]} | {price} |")
    (HERE / "results.md").write_text("\n".join(out) + "\n")
    print("\n".join(out[:24]))
    print(f"\nFull report: {HERE / 'results.md'}")


if __name__ == "__main__":
    main()
