# after-deadlock-fix: 3 run(s)

- commit (`/version`): a26af26dc0ae5b0a2f30090e42b7ac7faa33bcd3
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 9, 9, 9
- API settings: -; scenarios: all, rate scale 1.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 100.0 [99.8–100.0] | 3.1 [2.7–3.4] | 26.2 [24.2–27.6] | 220.2 [209.3–233.3] | 517.4 [500.5–520.7] | 0.00 % | 0 |
| browse_catalog | 35.0 [35.0–35.0] | 2.6 [2.4–2.7] | 14.1 [12.7–17.1] | 27.4 [25.0–30.9] | 57.0 [49.0–74.7] | 0.00 % | 0 |
| categories | 5.0 [5.0–5.0] | 3.8 [3.3–4.2] | 9.6 [6.9–9.7] | 34.6 [28.4–39.1] | 56.0 [48.5–77.6] | 0.00 % | 0 |
| checkout_pay | 13.3 [13.1–13.4] | 6.1 [5.1–6.7] | 18.5 [16.6–19.9] | 31.8 [28.8–39.9] | 68.5 [54.0–72.5] | 0.00 % | 0 |
| login | 2.0 [2.0–2.0] | 214.7 [207.2–228.8] | 459.8 [446.3–465.5] | 477.2 [473.5–488.8] | 517.4 [500.5–520.7] | 0.00 % | 0 |
| my_orders | 8.0 [8.0–8.0] | 8.6 [8.1–9.4] | 26.0 [25.3–30.7] | 44.2 [40.2–47.1] | 105.0 [65.4–107.8] | 0.00 % | 0 |
| product_page | 30.0 [30.0–30.0] | 1.9 [1.7–2.3] | 6.0 [5.0–18.7] | 28.2 [26.1–30.3] | 57.4 [48.3–76.9] | 0.00 % | 0 |
| register | 0.5 [0.5–0.5] | 215.2 [202.7–228.9] | 245.1 [217.2–255.0] | 255.9 [220.0–407.7] | 255.9 [220.3–472.7] | 0.00 % | 0 |
| seller_stats | 6.0 [6.0–6.0] | 12.5 [11.3–13.1] | 34.3 [29.1–35.0] | 49.5 [43.4–55.4] | 77.6 [59.7–105.8] | 0.00 % | 0 |

| resource (measured window) | run 1 | run 2 | run 3 |
|---|---|---|---|
| window_s | 60.7 | 60.4 | 60.7 |
| api_cpu_pct_of_1_core | 65.5 | 63.0 | 67.0 |
| api_throttled_s | 9.26 | 7.27 | 5.61 |
| api_cpu_s | 39.72 | 38.07 | 40.64 |
| api_rss_mb_start | 91.8 | 91.7 | 91.7 |
| api_rss_mb_max | 100.9 | 100.6 | 101.0 |
| api_rss_mb_end | 100.8 | 100.5 | 86.1 |
| db_cpu_pct_of_1_core | 10.7 | 10.1 | 11.3 |
| db_cpu_s | 6.47 | 6.09 | 6.83 |
| db_connections_max | 10 | 10 | 10 |
| db_idle_in_transaction_max | 6 | 2 | 3 |
| db_exec_ms_per_request | 0.47 | 0.46 | 0.49 |
| db_refused_connections | 0 | 0 | 0 |
| k6 exit (99 = a target missed) | 0 | 0 | 0 |
