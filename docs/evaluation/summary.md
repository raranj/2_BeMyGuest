# Evaluation & Analytics

We ran each AI feature on 12 curated, hand-labeled cases using its normal Django endpoint. For search, a match means the top-ranked gathering was relevant. For recipe suggestions, a match means both the dietary tag and the full allergen set were correct. After a warm-up request per feature, we timed one sequential request per case from dispatch to response. Median and nearest-rank p95 use successful AI responses. Failed and fallback cases count as accuracy misses. The small synthetic dataset measures performance on these cases.

Run 2026-12-01T02:10:36+00:00 · AMD Ryzen 7 9800X3D 8-Core Processor (16 logical CPUs) · Windows · Python 3.11.17 · CPU inference · OMP threads 8

| AI feature | Matches | Median | p95 | Timed | Failed / fallback |
| --- | ---: | ---: | ---: | ---: | ---: |
| Community Posts search | 12/12 (100.0%) | 11.8 ms | 13.8 ms | 12 | 0 / 0 |
| Recipe suggestions | 5/12 (41.7%) | 9,552.1 ms | 12,386.6 ms | 12 | 0 / 0 |

Recipe components matched on 6/12 dietary tags and 5/12 allergen sets.

![AI match accuracy](accuracy.png)

![AI response latency](latency.png)
