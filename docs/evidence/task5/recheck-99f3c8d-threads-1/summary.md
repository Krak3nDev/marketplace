# recheck-99f3c8d-threads-1: 3 run(s)

- commit (`/version`): 99f3c8dd4a9a47446a858e078aef31639996f325
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 0, 0, 0
- API settings: PASSWORD_HASHING_THREADS=1; scenarios: all, rate scale 1.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 99.7 [99.7–100.2] | 3.3 [2.6–5.9] | 27.0 [20.4–55.4] | 207.1 [193.8–309.8] | 517.6 [451.5–1216.1] | 0.00 % | 1 |
| browse_catalog | 35.0 [35.0–35.0] | 2.7 [2.2–4.0] | 12.6 [10.3–30.8] | 26.5 [22.4–55.2] | 62.0 [61.2–174.1] | 0.00 % | 0 |
| categories | 5.0 [5.0–5.0] | 4.1 [3.2–5.5] | 8.9 [7.6–15.9] | 29.9 [17.5–53.3] | 61.4 [42.0–110.0] | 0.00 % | 0 |
| checkout_pay | 13.1 [13.1–13.6] | 6.5 [5.3–10.0] | 26.4 [19.5–51.1] | 38.4 [34.6–137.7] | 72.5 [66.3–365.9] | 0.00 % | 0 |
| login | 2.0 [2.0–2.0] | 200.4 [191.6–235.7] | 417.8 [392.5–739.8] | 427.7 [408.5–1190.2] | 440.4 [432.6–1216.1] | 0.00 % | 1 |
| my_orders | 8.0 [8.0–8.0] | 9.1 [8.3–12.8] | 29.4 [21.4–69.9] | 45.0 [34.8–197.7] | 87.0 [58.0–330.9] | 0.00 % | 0 |
| product_page | 30.0 [30.0–30.0] | 2.1 [1.6–3.6] | 12.4 [5.8–22.2] | 18.4 [11.6–52.8] | 61.8 [61.6–176.3] | 0.00 % | 0 |
| register | 0.5 [0.5–0.5] | 391.7 [388.8–454.4] | 450.8 [444.9–641.3] | 497.2 [451.5–991.9] | 517.6 [451.5–1098.1] | 0.00 % | 0 |
| seller_stats | 6.0 [6.0–6.0] | 14.6 [10.7–22.3] | 40.7 [28.4–65.4] | 60.1 [36.9–189.3] | 97.9 [45.1–360.9] | 0.00 % | 0 |

| resource (measured window) | run 1 | run 2 | run 3 |
|---|---|---|---|
| window_s | 61.3 | 60.4 | 59.7 |
| api_cpu_pct_of_1_core | 60.2 | 79.3 | 64.8 |
| api_throttled_s | 3.74 | 14.41 | 4.82 |
| api_cpu_s | 36.92 | 47.9 | 38.67 |
| api_rss_mb_start | 84.6 | 91.5 | 90.2 |
| api_rss_mb_max | 95.4 | 100.5 | 99.3 |
| api_rss_mb_end | 95.1 | 94.8 | 92.6 |
| db_cpu_pct_of_1_core | 10.0 | 14.5 | 11.1 |
| db_cpu_s | 6.11 | 8.74 | 6.62 |
| db_connections_max | 12 | 13 | 12 |
| db_exec_ms_per_request | 0.46 | 0.61 | 0.49 |
| db_refused_connections | 0 | 0 | 0 |
| k6 exit (99 = a target missed) | 0 | 99 | 0 |
