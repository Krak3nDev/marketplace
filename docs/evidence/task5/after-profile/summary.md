# after-profile: 1 run(s)

- commit (`/version`): 3c6e956dc3c87bf1e029941bf93d2989541a9cc3
- host: Apple M5 Pro, 18 logical CPUs, Darwin 25.5.0; Docker VM: 18 CPUs, 25230258176 bytes, server 29.8.2
- limits: api 1 CPU / 512m, db 2 CPU / 1g, k6 2 CPU; other containers running: 9
- API settings: -; scenarios: all, rate scale 1.0, 10 s warm-up + 60 s measured per run

Median of the runs, [min–max] across runs.

| scenario | req/s | p50 ms | p95 ms | p99 ms | max ms | errors | dropped |
|---|---|---|---|---|---|---|---|
| **all (load:yes)** | 99.8 | 14.8 | 258.7 | 547.4 | 1225.2 | 0.00 % | 0 |
| browse_catalog | 35.0 | 8.9 | 135.4 | 248.2 | 718.4 | 0.00 % | 0 |
| categories | 5.0 | 18.2 | 135.4 | 263.6 | 418.6 | 0.00 % | 0 |
| checkout_pay | 13.2 | 16.8 | 316.9 | 696.4 | 904.5 | 0.00 % | 2 |
| login | 2.0 | 347.9 | 857.4 | 1053.3 | 1225.2 | 0.00 % | 1 |
| my_orders | 8.0 | 25.5 | 370.5 | 518.7 | 683.7 | 0.00 % | 0 |
| product_page | 30.0 | 7.5 | 134.2 | 245.0 | 601.4 | 0.00 % | 0 |
| register | 0.5 | 465.6 | 883.2 | 1000.7 | 1032.5 | 0.00 % | 0 |
| seller_stats | 6.0 | 41.4 | 361.8 | 548.0 | 701.0 | 0.00 % | 1 |

| resource (measured window) | run 1 |
|---|---|
| window_s | 60.6 |
| api_cpu_pct_of_1_core | 82.2 |
| api_throttled_s | 43.46 |
| api_cpu_s | 49.82 |
| api_rss_mb_start | 91.6 |
| api_rss_mb_max | 101.6 |
| api_rss_mb_end | 101.5 |
| db_cpu_pct_of_1_core | 16.2 |
| db_cpu_s | 9.79 |
| db_connections_max | 21 |
| db_exec_ms_per_request | 0.59 |
| db_refused_connections | 0 |
| k6 exit (99 = a target missed) | 99 |
