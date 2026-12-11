# Project Plan (Simplified): PC & Laptop Recommender

The goal is a small, working web app that can be built and demoed end to end. It keeps the parts the proposal promises (information retrieval, text mining, a unified ranking, compatible DIY builds, and evaluation) but makes each one small. **The app runs on a catalog of current products in Best Buy's title format, with December 2026 prices.** User reviews are reduced to a single rating score.

## 1. What the app does

1. The user enters:
   - a **budget**
   - a **use case**: gaming, student/office, content creation, or programming
   - a free-text description, if they want (e.g. "light and quiet, some Photoshop")
   - a few toggles: *need portability*, *already own monitor/keyboard*, *preferred brand*
   - what to show (laptops, desktop builds, or both) and what matters most (balanced, performance, value, or reviews)
   - optional filters (`engine/filters.py`):
     - hardware, applied to laptops and to desktop parts: minimum memory and storage, processor brand, graphics (dedicated, NVIDIA, AMD or Intel)
     - laptop only, which hides desktop builds: operating system, screen size, maximum weight, refresh rate, OLED
2. The app returns **one ranked list** mixing laptops and desktop builds assembled from the parts catalog. Each result shows:
   - its price
   - performance, value, match, and rating scores
   - the reasons it was recommended
3. Expanding a result shows its full specs (or the parts list for a desktop build) and its rating.

## 2. Simplifications vs. the original plan

| Original | Simplified |
|---|---|
| Crawling several retailers | **A fixed catalog** with December 2026 prices (see 3.1) |
| Review text mining | **Rating score only** (star average weighted by review count) |
| React frontend + separate API | **Flask** serving plain HTML/CSS/JS pages, in one process |
| Database server | JSON files loaded into memory |
| Beam search with many rules | Simple **enumeration + greedy upgrades** with core compatibility rules |
| Large user study | **Automated evaluation script** plus a short manual comparison table |

Dependencies: `flask` only. BM25, regex extraction, and scoring are plain Python, so everything is easy to explain in the report.

## 3. Components

### 3.1 Data: product catalog (`pipeline/catalog.py`)
- **Why not live data:** Best Buy no longer issues API keys to free email accounts, its terms prohibit automated scraping, and collecting listings by hand was too much work for this project.
- **What it is:** 72 current laptops and 150 desktop parts (plus 11 monitors and 7 keyboard-and-mouse sets), real models written in Best Buy's title format. `pipeline/make_catalog.py` writes them to `data/catalog/` as store-style listings (title, price, rating, spec attributes), so spec extraction and benchmark matching run on realistic titles.
- **Prices:** US street prices for December 2026, based on public price trackers and reviews (sources in the README).
- **Benchmarks:** `data/benchmarks/` holds approximate relative CPU and GPU performance tables.

### 3.2 Information retrieval
- `engine/search.py`: **BM25** over product names and specs, for the optional free-text query. For example, "thin 14 inch OLED" boosts matching laptops.
- `pipeline/match_benchmarks.py`: entity resolution of chip names to benchmark entries (see 3.3).

### 3.3 Text mining
Specs are extracted from the product titles, with a few spec attributes (weight, GPU length, case clearance, CPU power, cooler sockets) as extra input. Titles are long and detailed. For example: `ASUS - TUF Gaming B650-PLUS WIFI (Socket AM5) AMD B650 ATX DDR5 Motherboard`.
- `pipeline/extract_specs.py`: regex + dictionary extraction. Attribute values are preferred, and the title is the fallback.
  - **Laptops:** brand, CPU, GPU, RAM, storage, screen size, resolution/OLED, refresh rate, and weight.
  - **CPUs:** socket, cores, boost clock, TDP, and integrated graphics.
  - **GPUs:** chipset, VRAM, length, and recommended PSU wattage.
  - **Motherboards:** socket, form factor, and DDR generation.
  - **RAM:** DDR generation, capacity, and stick count.
  - **SSDs:** capacity and interface.
  - **PSUs:** wattage and form factor (ATX/SFX).
  - **Cases:** supported board sizes and maximum GPU length.
  - **Coolers:** supported sockets, and air vs. liquid.
- `pipeline/match_benchmarks.py`: normalizes chip names and links each one to its benchmark entry, with `difflib` string similarity as a fallback. Matching is strict, so an old card can't be mistaken for a newer one with a similar name (e.g. an HD 6850 for an RX 6800). Each match records how it was made (exact, contained, or fuzzy), so match accuracy can be reported. Laptop CPUs missing from the table are estimated from their model number.
- **Unparseable items:** items missing a field the recommender needs are dropped, and `build_dataset` lists them.
- `engine/query_parser.py`: maps free-text keywords to preference boosts. For example, "light" turns on the portability preference.

### 3.4 Ranking (`engine/`)
- **Profiles:** each use case defines weights over normalized features (CPU single/multi, GPU, RAM, storage, display).
- **Scores** (each 0–1):
  - **Performance P:** the weighted sum of the use-case features
  - **Value V:** P / price, normalized across candidates
  - **Match M:** brand preference, portability need, and free-text BM25 score
  - **Rating R:** Bayesian average of stars, `(n·avg + m·global_avg)/(n + m)`, so items with few reviews are pulled toward the average. Items with no rating get the global average. For a desktop build, R is the price-weighted average of its parts' ratings.
  - **Budget use B:** price / budget, so the ranking favors options that spend the budget
  - **Final:** `S = 0.40·P + 0.10·V + 0.15·M + 0.10·R + 0.25·B` by default. The "what matters most" option switches to other weights (e.g. Best value: `0.30·P + 0.35·V + 0.10·M + 0.10·R + 0.15·B`).
- **Hard filters:** price ≤ budget, use-case minimums (e.g. 16 GB RAM for gaming), the user's optional filters, and builds must be compatible. User minimums for memory and storage raise the use-case minimums, so the build generator also picks bigger parts.
- **Fairness between laptops and desktops:**
  - If the user doesn't own peripherals, the cheapest well-rated monitor and keyboard/mouse combo from the catalog are added to each desktop build as line items.
  - If portability is needed, desktops are excluded.
  - At most 5 desktop builds are shown, so near-duplicates don't crowd out laptops.

### 3.5 DIY build generator (`engine/builder.py`)
1. Enumerate every CPU + GPU pair (a CPU with integrated graphics may also go without a GPU). For each pair:
   - pick the cheapest compatible motherboard + case + PSU + cooler
   - add the cheapest RAM and SSD meeting the use-case minimums
   - spend leftover money on the RAM or SSD upgrade with the best performance gain per dollar
2. Drop builds over budget, keep the best build per CPU/GPU pair, and pass the strongest and best-value builds to the ranker.
3. Every build must pass `compatibility.py`:
   - CPU socket = motherboard socket
   - RAM DDR generation = motherboard
   - Motherboard form factor fits the case
   - GPU length ≤ case clearance (only when both values are known)
   - The cooler supports the CPU socket and its power
   - PSU wattage ≥ 1.3 × (CPU TDP + GPU power + 75 W), and the PSU form factor fits the case
   - There is a graphics source (a GPU or integrated graphics)

### 3.6 Web app (`app.py`, `templates/`, `static/`)
- `/`: one page with the input form and the ranked list (laptops and desktops together). Each result has score bars, a type badge, reasons, and an expandable specs/parts list.
- `/api/recommend`: the results as JSON
- `/api/meta`: catalog counts and brands

### 3.7 Evaluation (`eval/run_eval.py`)
- **Test grid:** 5 budgets ($600, $900, $1,300, $1,800, $2,500) × 4 use cases × portability on/off.
- **Automatic metrics:**
  - budget compliance (must be 100%)
  - compatibility (must be 100%)
  - average budget utilization
  - mix of laptops vs. desktops
  - spec-extraction accuracy and benchmark-match accuracy against small hand-labeled files
- **Ranking quality:** the script compares the system with two baselines (most expensive item within budget; GPU score only). For a handful of queries, you label relevance (0/1/2) in a CSV, and the script computes NDCG@5.
- The output is a markdown report you can paste into the report.

## 4. File Layout

```
CS 410/
├── app.py
├── requirements.txt          (flask)
├── README.md                 (setup, how to run, design notes, limitations)
├── data/                     catalog/ (product catalog), benchmarks/, labels/, processed.json
├── pipeline/                 catalog.py, make_catalog.py, extract_specs.py, match_benchmarks.py, build_dataset.py
├── engine/                   profiles.py, filters.py, features.py, search.py, query_parser.py, compatibility.py, builder.py, ranker.py
├── templates/ static/        HTML, CSS, a little JS
├── eval/                     run_eval.py, results.md
└── tests/                    test_compatibility.py, test_extract.py, test_recommend.py
```

## 5. How to run it

```bash
.venv/bin/python -m pipeline.make_catalog
```
```bash
.venv/bin/python -m pipeline.build_dataset
```
```bash
.venv/bin/python app.py
```
Then open http://localhost:5000. Setup steps are in the README.

## 6. Known Limitations (put these in the report)
- Some parts lack a spec needed for a compatibility check (e.g. GPU length or case clearance). Those checks are skipped when a value is unknown.
- Benchmark numbers are approximate tiers from public reviews, and CPU scores are estimated from specs.
- The scoring weights are hand-tuned, not learned.
