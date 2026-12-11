# PC & Laptop Recommender (CS 410 project)

A Flask web app that recommends **laptops and custom desktop builds in one ranked list**. You give it
a budget, a main use and any preferences. It returns the options that fit, each with a score
breakdown and the reasons it was chosen.

The app runs on a product catalog of 72 current laptops, 150 desktop parts, 11 monitors and 7
keyboard-and-mouse sets, written in Best Buy's title format with US prices from December 2026
(sources at the end).

**Contents**
- [Part 1: Using the software](#part-1-using-the-software)
  - [Install and run](#install-and-run)
  - [Using the web app](#using-the-web-app)
  - [Reading the results](#reading-the-results)
  - [Using the JSON API](#using-the-json-api)
  - [Changing products or prices](#changing-products-or-prices)
  - [Running the evaluation and tests](#running-the-evaluation-and-tests)
- [Part 2: How the software is implemented](#part-2-how-the-software-is-implemented)
  - [Architecture](#architecture)
  - [Project layout](#project-layout)
  - [Offline pipeline: from titles to structured data](#offline-pipeline-from-titles-to-structured-data)
  - [Online: answering a request](#online-answering-a-request)
  - [Evaluation method](#evaluation-method)
  - [Limitations](#limitations)
- [Price sources](#price-sources-december-2026)

---

# Part 1: Using the software

## Install and run

Python 3.10 or newer is required. Run these from the project folder.

1. Create a virtual environment and install Flask:
   ```bash
   python3 -m venv .venv
   ```
   ```bash
   .venv/bin/pip install -r requirements.txt
   ```
2. Write the product catalog to `data/catalog/`:
   ```bash
   .venv/bin/python -m pipeline.make_catalog
   ```
3. Extract specs and link benchmarks, which writes `data/processed.json`:
   ```bash
   .venv/bin/python -m pipeline.build_dataset
   ```
   This prints how many products were kept per category, plus any dropped product and why.
4. Start the web app:
   ```bash
   .venv/bin/python app.py
   ```
5. Open http://localhost:5000.

On Windows, use `.venv\Scripts\python` instead of `.venv/bin/python`.

## Using the web app

The page has one form. Results load as soon as the page opens, and again each time you click
**Find recommendations**.

**Main options**

| Field | What it does |
|---|---|
| Budget (USD) | The most you want to spend, $150–$20,000. Nothing over budget is shown, and options that use more of the budget rank higher. |
| Main use | Gaming, Student / office, Content creation, or Programming. This decides which specs matter (see [Use-case profiles](#use-case-profiles)). |
| Preferred brand (laptops) | Ranks laptops of that brand higher. Other options still appear. |
| Anything else? | Free text such as "light, OLED screen, some Photoshop". Recognized words change the ranking, and model names like "zenbook" are matched against product titles. |
| Show | Laptops and desktops, laptops only, or desktop builds only. |
| What matters most | Balanced, Most performance, Best value, or Best reviewed. This changes how the final score is weighted. |
| I need to carry it around | Laptops only, with lighter laptops ranked higher. |
| I already own a monitor, keyboard and mouse | Desktop builds no longer include them, so more of the budget goes to the PC itself. |

**More filters** (click to expand; the label shows how many are active, and **Clear filters**
resets them)

| Group | Filters |
|---|---|
| Hardware (laptops and desktop builds) | Minimum memory (8–64 GB), minimum storage (256 GB–2 TB), processor brand (Intel, AMD, Apple, Qualcomm), graphics (dedicated required, NVIDIA, AMD, or Intel) |
| Laptop only (hides desktop builds) | Operating system (Windows or macOS), screen size (compact, standard, large), maximum weight (3, 4 or 5 lb), minimum refresh rate (120, 144 or 240 Hz), OLED screen |

Filters are strict: anything that doesn't meet them is removed. If nothing is left, the page says
so; remove a filter or raise the budget.

**Tips for the description box**
- Words it understands include gaming, fps, video, editing, render, photoshop, coding, programming,
  machine learning, pytorch, oled, screen, storage, multitasking, light, portable, travel and
  battery, plus brand names ("asus", "macbook") and "laptop" or "desktop".
- The line above the results shows what it understood ("Understood from your description: …").
- It doesn't correct typos, and it doesn't understand negation ("not gaming" still counts as
  gaming). Words it doesn't know are ignored.

## Reading the results

The summary line says how many laptops and desktop builds were compared, what was understood from
your description, and which filters are active. Each result card shows:

- **Rank, type (laptop or desktop), name and total price.** Desktop prices include the monitor and
  keyboard/mouse unless you said you own them.
- **Five score bars, 0–100:**
  - *Performance*: how strong it is for your main use.
  - *Value*: performance per dollar compared with the best value among the options.
  - *Match*: how well it fits your brand, portability and description.
  - *Rating*: customer rating, adjusted for how many reviews there are.
  - *Budget use*: price as a share of your budget.
- **Reasons**, e.g. "Close to the top on performance", "Uses 98% of your budget", "Light and easy to
  carry".
- **Specs and parts list** (click to expand): key specs. Desktop builds also show every part with
  its price and rating, and products link to a Best Buy search for the model.

At most 5 desktop builds are shown, because builds that differ only in one part would otherwise fill
the list. The footer shows the score weights in use.

## Using the JSON API

The page calls two endpoints, which you can also use directly.

**`GET /api/recommend`** returns the ranked list.

| Parameter | Values |
|---|---|
| `budget` (required) | Number, 150–20000 |
| `use_case` | `gaming`, `office` (default), `creative`, `programming` |
| `brand` | Laptop brand, e.g. `Apple` |
| `q` | Free-text description (first 300 characters used) |
| `portable`, `own_peripherals`, `oled` | `on` / `true` / `1` |
| `form` | `laptop`, `desktop` |
| `priority` | `balanced` (default), `performance`, `value`, `rating` |
| `min_ram`, `min_storage` | `8`, `16`, `32`, `64` / `256`, `512`, `1000`, `2000` |
| `cpu_brand` | `intel`, `amd`, `apple`, `qualcomm` |
| `gpu` | `dedicated`, `nvidia`, `amd`, `intel` |
| `os` | `windows`, `macos` |
| `screen` | `compact`, `standard`, `large` |
| `max_weight` | `3`, `4`, `5` (pounds) |
| `min_refresh` | `120`, `144`, `240` |
| `limit` | Number of results, up to 30 (default 15) |

Example:
```bash
curl "http://localhost:5000/api/recommend?budget=1500&use_case=gaming&gpu=nvidia&priority=value"
```

The response has `results`, each with `rank`, `kind`, `name`, `price`, `scores`, `rating`, `specs`,
`reasons`, and for desktops `parts`. It also has `laptops` and `desktops` (how many were
compared), `understood`, `filters`, `priority` and `score_weights`. A bad budget or use case returns
HTTP 400 with an `error` message. Unknown filter values are ignored.

**`GET /api/meta`** returns the use cases, the laptop brands for the brand menu, and product
counts per category.

## Changing products or prices

All products are in [pipeline/catalog.py](pipeline/catalog.py), one line each:
`(title, price, average rating, review count, {spec attribute: value})`. Edit it, then rerun:

```bash
.venv/bin/python -m pipeline.make_catalog
```
```bash
.venv/bin/python -m pipeline.build_dataset
```

The running app reloads the data automatically. Titles must follow Best Buy's format, e.g.
`Brand - Model 15.6" ... - CPU - 16GB Memory - GPU - 1TB SSD - Color`. If `build_dataset` reports
a dropped product, its CPU or another required spec wasn't recognized. If a new chip shows
"estimated" instead of "exact", add it to the benchmark tables in `data/benchmarks/`.

## Running the evaluation and tests

```bash
.venv/bin/python -m eval.run_eval
```
This writes [eval/results.md](eval/results.md) (see [Evaluation method](#evaluation-method)).

To add NDCG@5, which needs human judgments, create a labeling template:
```bash
.venv/bin/python -m eval.run_eval --make-template
```
Fill the `relevance` column of `eval/relevance_template.csv` with 0 (bad), 1 (okay) or 2 (great),
save it as `eval/relevance_labels.csv`, and run the evaluation again.

Unit tests (30 tests: extraction, compatibility, filters, ranking and the API):
```bash
.venv/bin/python -m unittest discover -s tests -t .
```

---

# Part 2: How the software is implemented

## Architecture

The system has two halves. An **offline pipeline** turns raw product listings into structured data
once. An **online engine** answers each request from that data.

```
OFFLINE (run once)                                   ONLINE (each request)

pipeline/catalog.py                                  browser form / GET /api/recommend
   │ make_catalog.py                                    │ app.py (validate input)
   ▼                                                    ▼
data/catalog/*.json  (store-style listings)          engine/ranker.py
   │ build_dataset.py                                   ├─ query_parser.py   free text → preferences
   │   ├─ extract_specs.py     titles → specs           ├─ filters.py        hard filters, weight presets
   │   └─ match_benchmarks.py  chips → scores           ├─ builder.py        generate desktop builds
   ▼                                                    │    └─ compatibility.py
data/processed.json  ─────────── engine/data.py ──►     ├─ features.py       specs → 0–1 features
                                                        ├─ search.py         BM25 relevance
                                                        └─ score, sort, diversify, explain
                                                        ▼
                                                     JSON → static/app.js renders cards
```

The only dependency is Flask. Everything else (BM25, fuzzy matching, the build search) uses the
Python standard library.

## Project layout

| Path | Contents |
|---|---|
| `app.py` | Flask routes: `/`, `/api/recommend`, `/api/meta` |
| `templates/index.html`, `static/app.js`, `static/style.css` | The single page: form, result cards, score bars |
| `pipeline/catalog.py` | The product catalog |
| `pipeline/make_catalog.py` | Writes the catalog as store-style JSON listings to `data/catalog/` |
| `pipeline/extract_specs.py` | Text mining: spec extraction from titles and attributes |
| `pipeline/match_benchmarks.py` | Entity resolution: chip names → benchmark rows; CPU score estimates |
| `pipeline/build_dataset.py` | Runs extraction and matching, writes `data/processed.json` |
| `pipeline/common.py` | Paths and small file helpers |
| `data/benchmarks/` | `gpu.csv` (GPU scores and power), `laptop_cpu.csv` (laptop chips), `cpu_arch.csv` (per-architecture speed factors) |
| `data/labels/extraction_labels.json` | Hand-labeled titles and GPU names for measuring accuracy |
| `engine/profiles.py` | Use cases, feature weights, minimum requirements |
| `engine/features.py` | Normalizes specs to 0–1 features; performance and portability |
| `engine/query_parser.py` | Keyword rules for the description box |
| `engine/search.py` | Tokenizer and BM25 |
| `engine/filters.py` | Optional filters and score-weight presets |
| `engine/compatibility.py` | Desktop compatibility rules |
| `engine/builder.py` | Desktop build generator |
| `engine/ranker.py` | Candidate generation, scoring, diversification, reasons |
| `engine/data.py` | Loads `processed.json`, reloads it when the file changes |
| `eval/run_eval.py` | Evaluation over a query grid; writes `eval/results.md` |
| `tests/` | Unit tests |

## Offline pipeline: from titles to structured data

### 1. Catalog (`pipeline/catalog.py`, `pipeline/make_catalog.py`)

Each product is stored as a store listing: a Best Buy-style title, price, rating, review count, and
optional spec attributes such as `Product Weight: 4.6 pounds`. Specs are **not** stored as clean
fields. The pipeline has to recover them from the text, as it would with real store data. Each
listing also gets a stable SKU (a hash of its title) and a Best Buy search link.

### 2. Spec extraction: text mining (`pipeline/extract_specs.py`)

Regular expressions and keyword lists pull structured specs from each title, falling back to the
spec attributes when a title leaves something out.

- **Laptops:**
  - CPU, using one pattern per vendor naming scheme (e.g. "Core Ultra X7 358H", "Ryzen AI 9 HX 370",
    "Ryzen 7 260", "M5 Pro chip", "Snapdragon X2 Elite")
  - dedicated GPU (GeForce RTX/GTX, Radeon RX)
  - RAM, storage (GB/TB), screen size, refresh rate, OLED, weight (pounds converted to kg)
  - a 0–1 display score from resolution keywords (FHD, 2.5K, 3K, 4K…), OLED and refresh rate
- **Desktop parts:** each category has its own extractor:

  | Part | Extracted |
  |---|---|
  | CPU | socket, cores, boost clock, TDP, architecture, integrated graphics |
  | GPU | chipset, VRAM, card length, recommended PSU |
  | Motherboard | socket, board size, DDR4 or DDR5 |
  | Memory | kit size and DDR generation |
  | SSD | capacity |
  | Power supply | wattage, ATX or SFX |
  | Case | largest board size, maximum GPU length |
  | Cooler | supported sockets, air or liquid, how much CPU power it can handle |
  | Monitor | display score |

A product missing a required spec is dropped and reported (e.g. "missing cpu").

### 3. Benchmark linking: entity resolution (`pipeline/match_benchmarks.py`)

An extracted chip name ("NVIDIA GeForce RTX 5070 12GB") must be linked to a row in the benchmark
tables ("GeForce RTX 5070"). Matching tries three tiers in order:

1. **Exact** match after normalization (lowercase, drop filler words like "NVIDIA", "Laptop",
   "Graphics").
2. **Contained**: the benchmark name appears as whole words inside the product name; the longest
   match wins, so "RTX 5070 Ti" beats "RTX 5070".
3. **Strict fuzzy**: string similarity ≥ 0.9, and every number in the two names must be identical.
   This stops look-alikes such as "HD 6850" matching "RX 6800".

Desktop and laptop GPUs are separate rows, so a laptop RTX 5070 never gets the desktop card's score.

**CPU scores** are computed from specs, not looked up:
- *single-core* = boost clock × architecture speed factor (`cpu_arch.csv`)
- *multi-core* = single-core × effective cores^0.9 × power-class factor
- efficiency cores on hybrid Intel and Apple chips count 0.7 each
- the power class (desktop, HX, H, U) reflects how long a chip can sustain its clocks

A laptop chip missing from `laptop_cpu.csv` gets an estimate from its name (e.g. "Core Ultra 3xx"
means Panther Lake). Such products are marked "estimated".

The result, `data/processed.json`, holds every product with its extracted specs and scores.

## Online: answering a request

### Use-case profiles

Each use case defines how much each 0–1 feature counts (`engine/profiles.py`):

| Use case | Single-core CPU | Multi-core CPU | Graphics | Memory | Storage | Display |
|---|---|---|---|---|---|---|
| Gaming | 0.15 | 0.10 | **0.55** | 0.08 | 0.05 | 0.07 |
| Student / office | **0.35** | 0.15 | 0.05 | 0.20 | 0.10 | 0.15 |
| Content creation | 0.10 | **0.30** | 0.25 | 0.17 | 0.08 | 0.10 |
| Programming | 0.25 | **0.30** | 0.10 | 0.22 | 0.08 | 0.05 |

It also sets **minimums**:
- Gaming: 16 GB memory, 500 GB storage, and a graphics score of 14 (an entry-level dedicated GPU)
- Office: 8 GB memory and 256 GB storage
- Content creation: 16 GB memory, 500 GB storage, and a graphics score of 7 (a strong integrated GPU)
- Programming: 16 GB memory and 500 GB storage

### Features on fixed scales (`engine/features.py`)

Specs become 0–1 features on **fixed** scales, so a laptop and a desktop with the same specs get the
same score:

| Feature | Scale |
|---|---|
| CPU single-core | score ÷ 7 |
| CPU multi-core | score ÷ 85 |
| Graphics | GPU score ÷ 100 (desktop RTX 4090 = 100) |
| Memory | log scale, 4–64 GB (8 GB = 0.25, 16 GB = 0.5, 32 GB = 0.75) |
| Storage | log scale, 128 GB–4 TB |
| Display | from extraction. A desktop uses its monitor; if you own one, it's 0.5. |

**Performance** = Σ (use-case weight × feature).

### Understanding the description (`engine/query_parser.py`, `engine/search.py`)

1. **Keyword rules.** Regular expressions map words to preference changes. "editing" adds weight to
   multi-core CPU, graphics and memory; "light" or "travel" turns on portability; brand names set a
   brand preference; "laptop" or "desktop" sets the form. Recognized words are listed back to the
   user.
2. **BM25.** The remaining words, minus stopwords, are scored with BM25 (k1 = 1.5, b = 0.75)
   against each candidate's text (laptop title, or the names of all parts in a build). This is how
   model names like "zenbook" or "legion" work without a rule. If no word appears in any candidate,
   BM25 is skipped so it can't penalize everything.

### Filters (`engine/filters.py`)

The optional filters are applied as hard constraints:
- **Laptops** are checked one by one.
- **Builds:** the CPU and GPU lists are narrowed before building. "Dedicated GPU" removes
  integrated-graphics builds, and memory and storage minimums are raised so the generator picks
  bigger parts.
- **Laptop-only filters** hide desktop builds, as do macOS and Apple or Qualcomm processors.

### Desktop build generator (`engine/builder.py`, `engine/compatibility.py`)

Desktop builds are generated per request, within the budget left after the monitor and
keyboard/mouse:

1. **Pairs.** Try every CPU with every graphics card, plus "no card" when the CPU has integrated
   graphics. Skip pairs below the use case's graphics minimum or already over budget.
2. **Platform.** Pick the cheapest compatible motherboard, case, power supply and cooler.
3. **Memory and storage.** Add the cheapest RAM kit and SSD that meet the minimums.
4. **Upgrades.** Spend leftover money greedily: repeatedly take the memory or storage upgrade with
   the best performance gain per dollar that still fits the budget.
5. **Final check.** Run the compatibility checker on the finished build, and keep the best build
   per CPU + GPU pair.
6. **Keep 12 builds:** the 8 strongest and the 4 best performance-per-dollar, so cheaper options
   are represented.

**Compatibility rules:**
- CPU socket = motherboard socket
- memory DDR generation = motherboard
- the motherboard fits the case
- the graphics card fits the case, when both lengths are known
- the cooler supports the socket and the CPU's power
- power supply ≥ 1.3 × (CPU TDP + GPU power + 75 W), and at least the card's recommended wattage
- a Mini ITX case needs an SFX power supply
- there is a graphics source

### Scoring and ranking (`engine/ranker.py`)

Every laptop that passes the budget, minimums and filters, plus every generated build, gets five
0–1 scores:

| Score | Definition |
|---|---|
| **P** Performance | Use-case weighted sum of features |
| **V** Value | (P ÷ price) ÷ the best P ÷ price among candidates |
| **M** Match | Average of the active parts: brand (1 if it matches, 0.5 for desktops), portability (from weight, or screen size if weight is unknown), BM25 score ÷ the best BM25 score. 0.5 when none are active. |
| **R** Rating | Bayesian average of stars, `(n·avg + 25·global_avg) / (n + 25)`, mapped from 3.5–5 stars to 0–1. Builds use the price-weighted average of their parts. |
| **B** Budget use | price ÷ budget |

The final score is a weighted sum. The weights depend on "What matters most":

| Priority | P | V | M | R | B |
|---|---|---|---|---|---|
| Balanced (default) | 0.40 | 0.10 | 0.15 | 0.10 | 0.25 |
| Most performance | 0.55 | 0.05 | 0.05 | 0.10 | 0.25 |
| Best value | 0.30 | 0.35 | 0.10 | 0.10 | 0.15 |
| Best reviewed | 0.25 | 0.10 | 0.10 | 0.35 | 0.20 |

**Fair comparison between laptops and desktops:**
- Unless you own peripherals, each build includes the cheapest monitor and the cheapest keyboard/mouse
  rated at least 4.3 stars, so its price is a complete setup, like a laptop's.
- "Portable" removes desktops.
- After sorting, at most 5 desktop builds are kept in the list.

**Reasons** come from simple rules over the scores: top or near-top performance, best value, the
feature contributing most to performance, high rating with many reviews, light weight, brand match,
description match, peripherals included, and budget use.

## Evaluation method

`eval/run_eval.py` runs 40 queries: 5 budgets ($600–$2,500) × 4 use cases × portability on or off.
It reports:

- **Coverage:** queries with at least one result.
- **Budget compliance:** share of shown results within budget (should be 100%).
- **Compatibility:** generated builds that pass the checker (should be all).
- **Budget utilization** of the #1 result.
- **Comparison with two baselines** that rank the same candidates differently: *most expensive
  first* and *GPU score only*. It reports mean performance, value and price/budget of the top 5.
- **Extraction accuracy:** per-field accuracy on 14 hand-labeled laptop titles.
- **Benchmark matching accuracy:** 12 labeled GPU names, including look-alike traps that should
  *not* match.
- **NDCG@5**, optional, from human relevance labels (see
  [Running the evaluation and tests](#running-the-evaluation-and-tests)).

The latest results are in [eval/results.md](eval/results.md).

## Limitations

- **The prices are a snapshot, not live data.** The catalog is fixed, so prices don't follow the
  market.
- **Benchmark scores are approximate.** GPU scores are rough tiers compiled by hand, and CPU scores
  are estimated from cores, clocks and an architecture factor. Effects like the extra gaming speed
  of X3D processors, or 8 GB vs 16 GB versions of the same card, aren't modeled.
- **The extraction accuracy figures are optimistic.** The labeled titles were also used while
  developing the extractors, so 100% there doesn't mean 100% on new titles.
- **The description box is keyword-based.** No typo tolerance, no negation, and words it doesn't
  know are ignored.
- **Some compatibility checks may be skipped.** When a value like GPU length or case clearance is
  missing, that check is skipped. Cooler sockets default to AM4/AM5/LGA1700 if not listed.
- **The weights are hand-tuned, not learned.**

## Price sources (December 2026)

- GPUs: [PC Gamer GPU price watch](https://www.pcgamer.com/hardware/graphics-cards/graphics-card-price-watch-deals/), [Plumzoo lowest GPU prices](https://plumzoo.com/prices/graphics-cards), [GPU price history](https://gpupricehistory.com/us/rtx-5070/vs/rx-9070-xt), [Tech Insider GPU price tracking](https://tech-insider.org/gpu-price-tracking-2026-rtx-5090-6919-tomshardware-lowest-prices/), [PlanMyPC GPU price index](https://planmypc.com/gpu-prices)
- CPUs: [TechSpot best CPUs, late 2026](https://www.techspot.com/bestof/cpu-26-27/), [ComputingForGeeks CPU prices](https://computingforgeeks.com/cpu-prices/)
- RAM and SSDs: [Tech Insider DDR5 prices](https://tech-insider.org/ddr5-ram-prices-2026/), [Shattered.io RAM vs SSD prices](https://shattered.io/ram-vs-ssd-upgrade-dram-up-13-18-percent-client-ssd-under-5-percent-dec-9/), [Capital and Compute DDR4 tracker](https://capitalandcompute.net/memory-prices/ddr4/), [BuySellRam market update](https://www.buysellram.com/blog/ram-market-update/)
- Laptops: [Tom's Guide best laptops](https://www.tomsguide.com/computing/laptops/best-laptops), [TechSpot best laptops 2026](https://www.techspot.com/bestof/laptops-26/), [AppleScoop Mac prices 2026](https://applescoop.org/story/mac-prices-2026-every-model-macbook-neo-air-pro-imac-mac-mini-studio), [PC Gamer gaming laptop deals](https://www.pcgamer.com/black-friday-gaming-laptop-deals/), [Newegg RTX 50 laptops](https://www.newegg.com/insider/best-rtx-50-series-gaming-laptops-2026-which-one-is-right-for-you)
