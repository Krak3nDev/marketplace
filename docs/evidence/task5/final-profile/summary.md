# final-profile: 1 run(s)

- commit (`/version`): b0a469e31edda65bb406e5301fc5f1a927752bf8
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 9
- API settings: -; scenarios: all, rate scale 1.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 100.0 | 3.6 | 35.0 | 245.2 | 662.3 | 0.00 % | 0 |
| browse_catalog | 35.0 | 2.8 | 20.3 | 41.5 | 163.9 | 0.00 % | 0 |
| categories | 5.0 | 4.6 | 30.6 | 43.5 | 162.7 | 0.00 % | 0 |
| checkout_pay | 13.4 | 6.8 | 30.0 | 69.9 | 182.1 | 0.00 % | 0 |
| login | 2.0 | 242.6 | 477.0 | 560.5 | 662.3 | 0.00 % | 0 |
| my_orders | 8.0 | 9.0 | 37.2 | 89.2 | 211.1 | 0.00 % | 0 |
| product_page | 30.0 | 2.2 | 27.3 | 36.7 | 174.6 | 0.00 % | 0 |
| register | 0.5 | 205.9 | 259.4 | 265.1 | 265.9 | 0.00 % | 0 |
| seller_stats | 6.0 | 13.1 | 48.0 | 80.0 | 191.4 | 0.00 % | 0 |

| resource (measured window) | run 1 |
|---|---|
| window_s | 61.0 |
| api_cpu_pct_of_1_core | 66.4 |
| api_throttled_s | 8.53 |
| api_cpu_s | 40.53 |
| api_rss_mb_start | 91.7 |
| api_rss_mb_max | 101.3 |
| api_rss_mb_end | 96.5 |
| db_cpu_pct_of_1_core | 12.4 |
| db_cpu_s | 7.56 |
| db_connections_max | 17 |
| db_idle_in_transaction_max | 6 |
| db_exec_ms_per_request | 0.53 |
| db_refused_connections | 0 |
| k6 exit (99 = a target missed) | 0 |
