# after-hashing: 3 run(s)

- commit (`/version`): fd85dc00b710723adcde8db21eb2fb93278ae696
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 0, 0, 0
- API settings: -; scenarios: all, rate scale 1.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 99.8 [99.7–99.9] | 5.2 [2.7–6.2] | 65.2 [45.7–98.8] | 348.3 [280.1–391.7] | 540.4 [384.0–994.0] | 0.00 % | 0 |
| browse_catalog | 35.0 [35.0–35.0] | 3.2 [2.1–3.9] | 47.3 [30.2–62.6] | 68.5 [60.0–118.9] | 161.2 [84.0–282.5] | 0.00 % | 0 |
| categories | 5.0 [5.0–5.0] | 5.1 [3.3–9.9] | 31.5 [26.3–51.6] | 59.4 [46.5–101.4] | 68.4 [68.0–217.0] | 0.00 % | 0 |
| checkout_pay | 13.2 [13.1–13.3] | 7.3 [5.1–10.2] | 64.1 [18.8–92.1] | 86.6 [29.4–200.3] | 212.5 [103.7–504.4] | 0.00 % | 0 |
| login | 2.0 [2.0–2.0] | 208.4 [194.9–247.8] | 449.9 [370.4–619.9] | 521.4 [380.1–887.8] | 538.9 [384.0–994.0] | 0.00 % | 0 |
| my_orders | 8.0 [8.0–8.0] | 11.0 [8.2–15.7] | 75.0 [34.2–123.7] | 92.8 [51.5–234.6] | 178.9 [144.8–347.1] | 0.00 % | 0 |
| product_page | 30.0 [30.0–30.0] | 2.7 [1.5–3.6] | 50.6 [24.8–54.4] | 60.2 [54.4–118.8] | 98.7 [68.2–270.0] | 0.00 % | 0 |
| register | 0.5 [0.5–0.5] | 399.0 [356.8–443.9] | 523.8 [379.4–753.0] | 535.9 [381.2–815.8] | 540.4 [381.8–817.4] | 0.00 % | 0 |
| seller_stats | 6.0 [6.0–6.0] | 13.5 [9.2–18.3] | 79.7 [32.6–119.4] | 100.4 [41.1–222.0] | 132.6 [52.8–391.7] | 0.00 % | 0 |

| resource (measured window) | run 1 | run 2 | run 3 |
|---|---|---|---|
| window_s | 60.5 | 59.9 | 60.5 |
| api_cpu_pct_of_1_core | 68.0 | 72.7 | 59.8 |
| api_throttled_s | 25.94 | 27.85 | 14.4 |
| api_cpu_s | 41.11 | 43.52 | 36.19 |
| api_rss_mb_start | 91.5 | 91.1 | 91.4 |
| api_rss_mb_max | 100.5 | 100.0 | 100.9 |
| api_rss_mb_end | 99.8 | 100.0 | 100.4 |
| db_cpu_pct_of_1_core | 12.7 | 14.6 | 10.7 |
| db_cpu_s | 7.71 | 8.73 | 6.46 |
| db_connections_max | 21 | 28 | 14 |
| db_exec_ms_per_request | 0.67 | 0.7 | 0.61 |
| db_refused_connections | 0 | 0 | 0 |
| k6 exit (99 = a target missed) | 99 | 99 | 0 |
