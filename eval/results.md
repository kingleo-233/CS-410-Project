# Evaluation results

Grid: 5 budgets x 4 use cases x portability on/off = 40 queries.

## Automatic checks

| Metric | Result |
|---|---|
| Queries with at least one result | 35 / 40 |
| Budget compliance (shown results within budget) | 100.0% |
| Compatibility (all generated builds pass the checker) | 153 / 153 |
| Mean budget utilization of the #1 result | 98.2% |
| Spec extraction accuracy (14 hand-labeled titles) | cpu 100%, gpu 100%, ram_gb 100%, storage_gb 100%, screen_in 100%, refresh_hz 100% |
| GPU benchmark matching accuracy (12 labeled names, incl. look-alike traps) | 100% |

## System vs. baselines (mean over queries, top 5 results)

| Method | Performance P | Value V | Price / budget |
|---|---|---|---|
| system | 0.576 | 0.746 | 93.9% |
| most_expensive | 0.534 | 0.685 | 96.1% |
| gpu_only | 0.537 | 0.737 | 89.3% |

_No relevance labels yet: run `python -m eval.run_eval --make-template` and label the file._

## Per-query results

| Query | Candidates | Shown (laptop/desktop) | Over budget | #1 result | #1 price |
|---|---|---|---|---|---|
| gaming-600-any | 0 | 0/0 | 0 | (none) | - |
| gaming-600-portable | 0 | 0/0 | 0 | (none) | - |
| office-600-any | 8 | 8/0 | 0 | ASUS - Vivobook 14 14" WUXGA Laptop - Intel Core 5 120U - 16 | $600 |
| office-600-portable | 8 | 8/0 | 0 | ASUS - Vivobook 14 14" WUXGA Laptop - Intel Core 5 120U - 16 | $600 |
| creative-600-any | 0 | 0/0 | 0 | (none) | - |
| creative-600-portable | 0 | 0/0 | 0 | (none) | - |
| programming-600-any | 3 | 3/0 | 0 | ASUS - Vivobook 14 14" WUXGA Laptop - Intel Core 5 120U - 16 | $600 |
| programming-600-portable | 3 | 3/0 | 0 | ASUS - Vivobook 14 14" WUXGA Laptop - Intel Core 5 120U - 16 | $600 |
| gaming-900-any | 8 | 0/5 | 0 | Desktop build: Core i3-14100F + Radeon RX 7600 | $900 |
| gaming-900-portable | 0 | 0/0 | 0 | (none) | - |
| office-900-any | 25 | 5/5 | 0 | Desktop build: Core i7-14700K + UHD Graphics (integrated) | $860 |
| office-900-portable | 17 | 10/0 | 0 | Lenovo - IdeaPad Slim 5 14" WUXGA OLED Touch Laptop - AMD Ry | $900 |
| creative-900-any | 10 | 2/5 | 0 | Lenovo - IdeaPad Slim 5 14" WUXGA OLED Touch Laptop - AMD Ry | $900 |
| creative-900-portable | 2 | 2/0 | 0 | Lenovo - IdeaPad Slim 5 14" WUXGA OLED Touch Laptop - AMD Ry | $900 |
| programming-900-any | 18 | 5/5 | 0 | Desktop build: Core i7-14700K + UHD Graphics (integrated) | $860 |
| programming-900-portable | 10 | 10/0 | 0 | Lenovo - IdeaPad Slim 5 14" WUXGA OLED Touch Laptop - AMD Ry | $900 |
| gaming-1300-any | 17 | 5/5 | 0 | Desktop build: Core i7-14700K + Radeon RX 9060 XT | $1,300 |
| gaming-1300-portable | 9 | 9/0 | 0 | Apple - MacBook Air 13-inch Laptop - M5 chip Built for Apple | $1,299 |
| office-1300-any | 46 | 5/5 | 0 | Desktop build: Core Ultra 7 270K Plus + Intel Graphics (inte | $1,285 |
| office-1300-portable | 36 | 10/0 | 0 | Apple - MacBook Air 13-inch Laptop - M5 chip Built for Apple | $1,299 |
| creative-1300-any | 29 | 5/5 | 0 | Desktop build: Core i9-14900K + Radeon RX 7600 | $1,290 |
| creative-1300-portable | 20 | 10/0 | 0 | ASUS - Zenbook A14 14" OLED Copilot+ PC - Snapdragon X2 Elit | $1,300 |
| programming-1300-any | 37 | 5/5 | 0 | Desktop build: Core i9-14900K + UHD Graphics (integrated) | $1,240 |
| programming-1300-portable | 28 | 10/0 | 0 | ASUS - Zenbook A14 14" OLED Copilot+ PC - Snapdragon X2 Elit | $1,300 |
| gaming-1800-any | 24 | 5/5 | 0 | Desktop build: Core i7-14700K + Radeon RX 9070 XT | $1,785 |
| gaming-1800-portable | 15 | 10/0 | 0 | Apple - MacBook Air 13-inch Laptop - M5 chip Built for Apple | $1,699 |
| office-1800-any | 58 | 5/5 | 0 | Desktop build: Core i9-14900K + GeForce RTX 3050 | $1,795 |
| office-1800-portable | 47 | 10/0 | 0 | Apple - MacBook Air 13-inch Laptop - M5 chip Built for Apple | $1,699 |
| creative-1800-any | 40 | 5/5 | 0 | Desktop build: Core i9-14900K + Radeon RX 9060 XT | $1,765 |
| creative-1800-portable | 31 | 10/0 | 0 | Dell - XPS 14 14" 2.8K OLED Touch Laptop - Intel Core Ultra  | $1,700 |
| programming-1800-any | 49 | 5/5 | 0 | Desktop build: Core i9-14900K + Radeon RX 9060 XT | $1,765 |
| programming-1800-portable | 39 | 10/0 | 0 | Apple - MacBook Air 13-inch Laptop - M5 chip Built for Apple | $1,699 |
| gaming-2500-any | 35 | 5/5 | 0 | Desktop build: Core i9-14900K + Radeon RX 9070 XT | $2,440 |
| gaming-2500-portable | 25 | 10/0 | 0 | Lenovo - Legion Pro 5i 16" WQXGA OLED 240Hz Gaming Laptop -  | $2,500 |
| office-2500-any | 70 | 5/5 | 0 | Desktop build: Core i9-14900K + Radeon RX 9070 XT | $2,440 |
| office-2500-portable | 58 | 10/0 | 0 | ASUS - ROG Zephyrus G14 14" 3K OLED 120Hz Gaming Laptop - AM | $2,200 |
| creative-2500-any | 54 | 5/5 | 0 | Desktop build: Core i9-14900K + Radeon RX 9070 XT | $2,440 |
| creative-2500-portable | 42 | 10/0 | 0 | Lenovo - Legion Pro 5i 16" WQXGA OLED 240Hz Gaming Laptop -  | $2,500 |
| programming-2500-any | 62 | 5/5 | 0 | Desktop build: Core i9-14900K + Radeon RX 9070 XT | $2,440 |
| programming-2500-portable | 50 | 10/0 | 0 | Lenovo - Legion Pro 5i 16" WQXGA OLED 240Hz Gaming Laptop -  | $2,500 |
