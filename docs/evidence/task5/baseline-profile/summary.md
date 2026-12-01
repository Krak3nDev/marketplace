# baseline-profile: 1 run(s)

- commit (`/version`): c32e4575e44d479d7920e604aec355f814f5c29b
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 6
- API settings: -; scenarios: all, rate scale 1.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 99.6 | 23.5 | 338.4 | 434.4 | 1283.2 | 0.00 % | 3 |
| browse_catalog | 35.0 | 21.8 | 306.2 | 379.3 | 562.7 | 0.00 % | 0 |
| categories | 5.0 | 21.2 | 246.3 | 362.5 | 489.8 | 0.00 % | 0 |
| checkout_pay | 13.1 | 9.2 | 255.4 | 462.5 | 1283.2 | 0.00 % | 1 |
| login | 2.0 | 194.2 | 397.9 | 508.3 | 603.9 | 0.00 % | 0 |
| my_orders | 8.0 | 84.2 | 404.9 | 641.7 | 1003.8 | 0.00 % | 1 |
| product_page | 30.0 | 19.3 | 302.4 | 368.7 | 546.5 | 0.00 % | 0 |
| register | 0.5 | 371.4 | 406.4 | 411.2 | 412.9 | 0.00 % | 0 |
| seller_stats | 6.0 | 34.4 | 415.1 | 557.3 | 1104.2 | 0.00 % | 1 |

| resource (measured window) | run 1 |
|---|---|
| window_s | 60.4 |
| api_cpu_pct_of_1_core | 61.5 |
| api_throttled_s | 0.16 |
| api_cpu_s | 37.15 |
| api_rss_mb_start | 91.6 |
| api_rss_mb_max | 102.4 |
| api_rss_mb_end | 102.4 |
| db_cpu_pct_of_1_core | 13.9 |
| db_cpu_s | 8.42 |
| db_connections_max | 44 |
| db_exec_ms_per_request | 0.59 |
| db_refused_connections | 0 |
| k6 exit (99 = a target missed) | 99 |
