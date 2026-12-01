# final: 3 run(s)

- commit (`/version`): b0a469e31edda65bb406e5301fc5f1a927752bf8
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 9, 10, 0
- API settings: -; scenarios: all, rate scale 1.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 99.8 [99.8–99.9] | 3.2 [3.2–3.9] | 27.3 [23.9–34.7] | 213.8 [207.2–243.3] | 568.3 [475.9–653.8] | 0.00 % | 0 |
| browse_catalog | 35.0 [35.0–35.0] | 2.6 [2.6–3.1] | 16.3 [13.3–23.9] | 34.7 [24.8–42.9] | 76.6 [73.3–77.7] | 0.00 % | 0 |
| categories | 5.0 [5.0–5.0] | 3.9 [3.8–5.6] | 26.7 [8.7–31.2] | 39.8 [39.0–43.0] | 74.4 [65.4–79.0] | 0.00 % | 0 |
| checkout_pay | 13.2 [13.2–13.2] | 6.7 [6.1–7.4] | 20.2 [18.9–26.9] | 45.8 [40.9–53.7] | 113.1 [95.4–181.6] | 0.00 % | 0 |
| login | 2.0 [2.0–2.0] | 205.7 [204.6–238.0] | 467.3 [427.9–485.2] | 511.2 [473.2–557.7] | 568.3 [475.9–653.8] | 0.00 % | 0 |
| my_orders | 8.0 [8.0–8.0] | 8.9 [8.3–9.4] | 23.7 [23.5–29.1] | 62.7 [52.5–73.9] | 117.4 [93.8–164.1] | 0.00 % | 0 |
| product_page | 30.0 [30.0–30.0] | 2.1 [2.1–2.4] | 7.5 [7.3–25.0] | 32.6 [26.1–38.0] | 77.2 [76.3–90.3] | 0.00 % | 0 |
| register | 0.5 [0.5–0.5] | 199.9 [199.0–228.0] | 266.0 [220.9–300.6] | 272.2 [227.2–331.7] | 273.9 [229.5–332.4] | 0.00 % | 0 |
| seller_stats | 6.0 [6.0–6.0] | 11.6 [11.1–13.8] | 34.6 [26.8–42.2] | 57.6 [54.9–91.5] | 87.9 [67.7–135.0] | 0.00 % | 0 |

| resource (measured window) | run 1 | run 2 | run 3 |
|---|---|---|---|
| window_s | 62.6 | 59.5 | 60.8 |
| api_cpu_pct_of_1_core | 67.4 | 65.7 | 64.9 |
| api_throttled_s | 10.23 | 4.68 | 6.13 |
| api_cpu_s | 42.19 | 39.1 | 39.47 |
| api_rss_mb_start | 91.8 | 91.8 | 91.8 |
| api_rss_mb_max | 100.9 | 100.9 | 101.1 |
| api_rss_mb_end | 94.7 | 100.8 | 87.9 |
| db_cpu_pct_of_1_core | 12.3 | 11.1 | 11.0 |
| db_cpu_s | 7.68 | 6.61 | 6.69 |
| db_connections_max | 13 | 11 | 11 |
| db_idle_in_transaction_max | 4 | 8 | 6 |
| db_exec_ms_per_request | 0.57 | 0.49 | 0.5 |
| db_refused_connections | 0 | 0 | 0 |
| k6 exit (99 = a target missed) | 0 | 0 | 0 |
