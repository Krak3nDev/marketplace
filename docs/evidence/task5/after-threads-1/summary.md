# after-threads-1: 3 run(s)

- commit (`/version`): 99f3c8dd4a9a47446a858e078aef31639996f325
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 10, 9, 9
- API settings: PASSWORD_HASHING_THREADS=1; scenarios: all, rate scale 1.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 99.9 [99.7–100.0] | 2.2 [2.1–2.6] | 16.8 [15.9–17.2] | 199.5 [198.4–200.0] | 465.2 [464.4–485.9] | 0.00 % | 0 |
| browse_catalog | 35.0 [35.0–35.0] | 1.9 [1.8–2.2] | 8.5 [8.5–12.0] | 18.6 [17.8–21.4] | 42.2 [34.7–45.6] | 0.00 % | 0 |
| categories | 5.0 [5.0–5.0] | 2.9 [2.6–3.4] | 8.5 [7.9–13.2] | 25.4 [12.8–36.9] | 44.7 [27.7–48.8] | 0.00 % | 0 |
| checkout_pay | 13.2 [13.1–13.4] | 4.8 [4.7–5.2] | 14.1 [14.0–14.4] | 21.6 [20.8–26.2] | 41.3 [37.5–54.3] | 0.00 % | 0 |
| login | 2.0 [2.0–2.0] | 191.6 [188.9–193.3] | 379.3 [373.2–384.9] | 403.4 [391.7–433.6] | 406.6 [404.3–436.6] | 0.00 % | 0 |
| my_orders | 8.0 [8.0–8.0] | 5.9 [5.8–6.8] | 16.6 [16.4–17.6] | 25.4 [25.1–31.6] | 62.8 [45.3–77.3] | 0.00 % | 0 |
| product_page | 30.0 [30.0–30.0] | 1.3 [1.3–1.6] | 4.9 [4.5–5.3] | 17.7 [9.1–27.0] | 45.6 [29.0–50.3] | 0.00 % | 0 |
| register | 0.5 [0.5–0.5] | 381.6 [365.9–398.6] | 428.6 [424.0–458.6] | 454.9 [454.0–478.4] | 465.2 [464.4–485.9] | 0.00 % | 0 |
| seller_stats | 6.0 [6.0–6.0] | 8.4 [8.2–9.6] | 20.6 [19.2–20.8] | 32.9 [30.4–45.2] | 67.4 [48.2–73.4] | 0.00 % | 0 |

| resource (measured window) | run 1 | run 2 | run 3 |
|---|---|---|---|
| window_s | 60.4 | 60.2 | 60.2 |
| api_cpu_pct_of_1_core | 60.9 | 58.7 | 58.4 |
| api_throttled_s | 3.99 | 3.04 | 2.36 |
| api_cpu_s | 36.79 | 35.37 | 35.19 |
| api_rss_mb_start | 86.7 | 91.1 | 91.8 |
| api_rss_mb_max | 95.9 | 100.8 | 99.3 |
| api_rss_mb_end | 92.2 | 99.0 | 94.1 |
| db_cpu_pct_of_1_core | 9.9 | 9.2 | 9.1 |
| db_cpu_s | 5.98 | 5.51 | 5.48 |
| db_connections_max | 12 | 12 | 12 |
| db_exec_ms_per_request | 0.47 | 0.45 | 0.47 |
| db_refused_connections | 0 | 0 | 0 |
| k6 exit (99 = a target missed) | 0 | 0 | 0 |
